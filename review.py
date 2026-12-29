"""Prepare a context packet and compare reviewer decisions. Python 3.10+, offline."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ACTIONS = {"KEEP", "REVISE", "ASK", "SPLIT"}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def rule_matches(rule, row):
    """Match known attributes and keep all candidates for missing context."""
    return all(rule[k] == "*" or row[k] in ("不明", rule[k])
               for k in ("speaker", "listener", "setting"))


def collect(folder):
    """Keep every occurrence of a shared key; never infer the speaker from Korean."""
    with (folder / "lines.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    guide = read_json(folder / "guide.json")
    groups = {}
    seen = set()
    for row in rows:
        fields = ("scene", "id", "previous_id", "speaker", "listener", "setting", "ja", "ko")
        if None in row or not all((row.get(k) or "").strip() for k in fields):
            raise ValueError("Missing field or malformed CSV row")
        if row["scene"] in seen:
            raise ValueError("Duplicate scene key: " + row["scene"])
        seen.add(row["scene"])
        group = groups.setdefault(row["id"], {"occurrences": [], "evidence": []})
        group["occurrences"].append(row)
        for entry in guide:
            if rule_matches(entry, row):
                if entry not in group["evidence"]:
                    group["evidence"].append(entry)
    if not groups:
        raise ValueError("No lines found")
    return {"build": read_json(folder / "build.json"), "groups": groups}


def make_prompt(packet):
    instructions = (ROOT / "prompts/review.md").read_text(encoding="utf-8")
    return instructions + "\n" + json.dumps(packet, indent=2, ensure_ascii=False) + "\n"


def validate(packet, decisions):
    """Check keys and references. A valid citation does not guarantee a sound decision."""
    if not isinstance(decisions, list):
        raise ValueError("Expected a JSON list")
    indexed = {}
    for item in decisions:
        if not isinstance(item, dict):
            raise ValueError("Expected an object per ID")
        key = item.get("id")
        if not isinstance(key, str) or key not in packet["groups"] or key in indexed:
            raise ValueError(f"Unknown or duplicate ID: {key}")
        valid_refs = {r["ref"] for r in packet["groups"][key]["evidence"]}
        refs = item.get("refs")
        if not isinstance(refs, list) or not all(isinstance(r, str) and r in valid_refs for r in refs):
            raise ValueError(f"Invalid reference for {key}")
        if valid_refs and not refs:
            raise ValueError(f"Missing reference for {key}")
        if not isinstance(item.get("action"), str) or item["action"] not in ACTIONS:
            raise ValueError(f"Invalid action for {key}")
        if not isinstance(item.get("reason"), str) or not item["reason"].strip():
            raise ValueError(f"Missing reason for {key}")
        indexed[key] = item
    if indexed.keys() != packet["groups"].keys():
        raise ValueError("Missing decisions: " + ", ".join(sorted(packet["groups"].keys() - indexed.keys())))
    return indexed


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data", type=Path, default=ROOT / "demo")
    cli.add_argument("--review", type=Path, help="Review JSON to validate and display")
    cli.add_argument("--compare", type=Path, help="Optional reference JSON for comparison")
    cli.add_argument("--prompt", type=Path, help="Write a self-contained prompt to a new file")
    args = cli.parse_args()
    packet = collect(args.data)
    if args.prompt:
        with args.prompt.open("x", encoding="utf-8") as stream:
            stream.write(make_prompt(packet))
        print(f"Prompt saved locally: {args.prompt}")
    if args.compare and not args.review:
        cli.error("--compare requires --review")
    if not args.review:
        for key, group in packet["groups"].items():
            refs = ", ".join(r["ref"] for r in group["evidence"])
            print(f"{key}  {len(group['occurrences'])} scene(s)  {refs}")
        return
    decisions = validate(packet, read_json(args.review))
    reference = validate(packet, read_json(args.compare)) if args.compare else None
    hits = 0
    for key in packet["groups"]:
        item = decisions[key]
        result = ""
        if reference:
            other = reference[key]["action"]
            same = other == item["action"]
            hits += int(same)
            result = " [match]" if same else f" [check: {other}]"
        print(f"{key}  {item['action']}{result}  {item['reason']}")
    if reference:
        print(f"Agreement on action only: {hits}/{len(decisions)} IDs")


if __name__ == "__main__":
    main()
