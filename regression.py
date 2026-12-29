"""Simulate a localization patch without overwriting any source data."""
from __future__ import annotations

import argparse
from copy import deepcopy

from review import ROOT, collect, read_json, rule_matches


def apply_patch(packet, patch):
    """Rebuild the ID groups after the proposed fix, preserving the original packet."""
    edited = deepcopy(packet)
    groups = {}
    remaining = dict(patch["changes"])
    for group in edited["groups"].values():
        for row in group["occurrences"]:
            change = remaining.pop(row["scene"], {})
            if set(change) - {"id", "ko"}:
                raise ValueError("A dialogue patch must not rewrite the scenario")
            row.update(change)
            group_out = groups.setdefault(row["id"], {"occurrences": [], "evidence": []})
            group_out["occurrences"].append(row)
            for rule in group["evidence"]:
                if rule_matches(rule, row) and rule not in group_out["evidence"]:
                    group_out["evidence"].append(rule)
    if remaining:
        raise ValueError("Unknown scene: " + ", ".join(remaining))
    edited["groups"] = groups
    edited["build"]["version"] = patch["version"]
    return edited


def check(group):
    """For this script only, a required address is the text preceding the first comma."""
    rows = group["occurrences"]
    if len({row["ko"] for row in rows}) != 1:
        return "CONFLICT", "同じIDに複数の訳文が割り当てられています"
    terms = set()
    for row in rows:
        choices = {rule["term"] for rule in group["evidence"] if rule_matches(rule, row)}
        if len(choices) != 1:
            return "ASK", "呼称を確定するために話者や設定を確認"
        terms.update(choices)
    if len(terms) > 1:
        return "SPLIT", " / ".join(sorted(terms)) + " の両方が必要"
    current = rows[0]["ko"].partition(",")[0].strip()
    target = terms.pop()
    if current != target:
        return "REVISE", f"{current} → {target}"
    return "KEEP", f"{target}（設定どおり）"


def report(packet):
    result = []
    for key, group in packet["groups"].items():
        action, reason = check(group)
        result.append((key, action, reason))
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--markdown", action="store_true", help="Print a GitHub Markdown report")
    args = cli.parse_args()
    before = collect(ROOT / "demo")
    after = apply_patch(before, read_json(ROOT / "demo/patch.json"))
    if args.markdown:
        print("# 呼称の再検証　｜　『灯台守の夜』\n")
        print("架空の修正案をメモリ上で適用した結果です。判定対象は呼びかけの部分だけです。"
              " 文体・自然さ・表示領域は別途確認が必要です。\n")
    for packet, stage in ((before, "修正前"), (after, "修正案の適用後")):
        rows = report(packet)
        open_items = [key for key, action, _ in rows if action != "KEEP"]
        header = f"{packet['build']['version']}　{stage}"
        if args.markdown:
            print(f"## {header}\n\n| 文字列ID | 判定 | 根拠 |\n| --- | --- | --- |")
        else:
            print(header)
        for key, action, reason in rows:
            if args.markdown:
                print(f"| {key} | {action} | {reason} |")
            else:
                print(f"{key:10}  {action:8}  {reason}")
        print("\n未解決のID　" + ("、".join(open_items) or "なし") + "\n")
    if args.markdown:
        print("## 残る確認事項\n\n無線の話者は未確定です。担当者の回答を受けてから呼称を確認します。"
              " その後、実際のビルドで両ルートの表示を確認する想定です。\n")
        print("[開発チームへの起票例](implementation.md) · [修正データ](../demo/patch.json) · [概要](../README.md)")


if __name__ == "__main__":
    main()
