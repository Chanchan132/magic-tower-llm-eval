"""The v0.14 pilot includes both full logs and retained-route evidence."""
import json
import unittest
from collections import Counter

from scripts import rage_study as study


class RageStudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = study.pilot_rows()

    def test_pilot_evidence(self):
        rows = self.rows
        self.assertEqual(Counter(r["tower"] for r in rows), dict(K=6, M=5, S=6, W=6))
        self.assertEqual(sum(r["outcome"] == "通關" for r in rows), 22)
        self.assertEqual(sum(r["turns"] for r in rows), 339)
        self.assertEqual(sum(r["rewindCount"] for r in rows), 33)
        self.assertEqual(sum(r["invalid"] for r in rows), 1)
        logs = [study.ROOT / r["path"] for r in rows if r["moves"] is not None]
        self.assertEqual(len(logs), 23)
        self.assertCountEqual(logs, (study.ROOT / study.FOLDER / "pilot").glob("*.json"))
        for row in rows:
            self.assertIsNotNone(row["moves"])
            self.assertIsNotNone(row["first"])
            self.assertTrue(row["path"].startswith("benchmarks/v0.14-rage/pilot/"))
        index = (study.ROOT / "docs/models/rage.json").read_text(encoding="utf-8")
        self.assertEqual(json.loads(index), rows)

    def test_pair_transfer(self):
        k = [r for r in self.rows if r["tower"] == "K"]
        self.assertEqual(len({tuple(r["route"]) for r in k}), 1)
        self.assertTrue(all((r["fixedProb"], r["mateProb"]) == (1, 0) for r in k))
        sw = [r for r in self.rows if r["tower"] in "SW"]
        self.assertEqual(len({tuple(r["route"]) for r in sw}), 5)
        self.assertTrue(all(r["fixedProb"] == r["mateProb"] == 1 for r in sw))
        self.assertFalse(any(r["sameHit"] for r in self.rows))

    def test_shared_tickets(self):
        actual = Counter(r["fixedProb"] for r in self.rows if r["tower"] == "M")
        self.assertEqual(actual, {0.354: 4, 0.187: 1})
        self.assertEqual(study.joint_law(self.rows), {0: 25828, 1: 12, 4: 6692, 5: 7468})
