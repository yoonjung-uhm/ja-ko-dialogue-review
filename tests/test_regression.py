from copy import deepcopy
import unittest

from review import ROOT, collect, read_json
from regression import apply_patch, check, report


class TestPatch(unittest.TestCase):
    def setUp(self):
        self.before = collect(ROOT / "demo")
        self.patch = read_json(ROOT / "demo/patch.json")

    def test_overwriting_shared_value_breaks_other_route(self):
        group = deepcopy(self.before["groups"]["DLG_042"])
        for row in group["occurrences"]:
            row["ko"] = "오빠, 이쪽이야."
        self.assertEqual(check(group)[0], "SPLIT")

    def test_even_a_correct_text_pair_needs_two_ids(self):
        group = deepcopy(self.before["groups"]["DLG_042"])
        group["occurrences"][1]["ko"] = "오빠, 이쪽이야."
        self.assertEqual(check(group)[0], "CONFLICT")

    def test_only_unknown_speaker_remains_unresolved(self):
        original = deepcopy(self.before)
        after = apply_patch(self.before, self.patch)
        self.assertEqual(original, self.before)
        actions = {key: act for key, act, _ in report(after)}
        self.assertEqual(len(actions), 7)
        self.assertEqual(actions["DLG_042_R"], "KEEP")
        self.assertEqual(actions["DLG_042_M"], "KEEP")
        self.assertEqual(actions["DLG_043"], "KEEP")
        self.assertEqual([(k, a) for k, a in actions.items() if a != "KEEP"], [("DLG_045", "ASK")])

    def test_reject_unknown_scene_or_change_in_speaker(self):
        for invalid in ({"missing": {"ko": "?"}}, {"radio": {"speaker": "ミオ"}}):
            with self.assertRaises(ValueError):
                apply_patch(self.before, {"version": "bad", "changes": invalid})


if __name__ == "__main__":
    unittest.main()
