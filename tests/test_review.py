from copy import deepcopy
import unittest
from review import ROOT, collect, make_prompt, read_json, validate


class TestReview(unittest.TestCase):
    def setUp(self):
        self.packet = collect(ROOT / "demo")
        self.key = read_json(ROOT / "demo/reference.json")

    def test_shared(self):
        group = self.packet["groups"]["DLG_042"]
        self.assertEqual([s["previous_id"] for s in group["occurrences"]], ["DLG_042_R", "DLG_042_M"])
        self.assertEqual({r["ref"] for r in group["evidence"]}, {"CAST-R", "CAST-M"})

    def test_context(self):
        groups = self.packet["groups"]
        self.assertEqual([r["ref"] for r in groups["DLG_043"]["evidence"]], ["DUTY"])
        self.assertEqual([r["ref"] for r in groups["DLG_044"]["evidence"]], ["CAST-M"])

    def test_uncertainty(self):
        sources = self.packet["groups"]["DLG_045"]["evidence"]
        self.assertEqual({s["term"] for s in sources}, {"형", "오빠"})

    def test_no_key_in_prompt(self):
        prompt = make_prompt(self.packet)
        for entry in self.key:
            self.assertNotIn(entry["reason"], prompt)

    def test_valid(self):
        self.assertEqual(len(validate(self.packet, self.key)), 6)

    def test_invalid(self):
        for invalid in (self.key[1:], self.key + self.key[:1]):
            with self.assertRaises(ValueError):
                validate(self.packet, invalid)
        for field, value in [("id", "UNKNOWN"), ("refs", ["DUTY"]), ("refs", []),
                             ("reason", "  "), ("action", "BAD")]:
            changed = deepcopy(self.key)
            changed[0][field] = value
            with self.assertRaises(ValueError):
                validate(self.packet, changed)


if __name__ == "__main__":
    unittest.main()
