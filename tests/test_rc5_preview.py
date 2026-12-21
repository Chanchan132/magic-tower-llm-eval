"""Keep the RC5 public snapshot de-identified and separate from the leaderboard."""
import csv
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "reports/rc5-4259"


def read_table(name):
    with (STUDY / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Preview(unittest.TestCase):
    def test_public_fields_and_coverage(self):
        runs = json.loads((STUDY / "runs.json").read_text(encoding="utf-8"))
        cases = read_table("cases.csv")
        index = {(r["condition"], r["tower"], r["model"]): r for r in cases}
        self.assertEqual((len(runs), len(cases), len(index)), (20, 20, 20))
        for run in runs:
            self.assertEqual(set(run), {"condition", "model", "tower", "effort", "commands", "public_checksum"})
            row = index.pop((run["condition"], run["tower"], run["model"]))
            self.assertEqual(run["effort"], row["effort"])
            self.assertEqual(run["commands"].count("INVALID"), int(row["invalid"]))
            self.assertRegex(run["public_checksum"], r"^[a-f0-9]{64}$")
            for command in run["commands"]:
                self.assertRegex(command, r"^(INVALID|(R(1|2|4|5|7E?|8|10|11E?|12|14E?) )?([ABCYN]|BELL [0-4]|P [0-8] [0-8]))$")

    def test_prompt_and_rewind_counts(self):
        cases = read_table("cases.csv")
        for cond, expected in [("Hint", (4, 3, 9, 7, 2)), ("Hint+", (8, 4, 10, 9, 1))]:
            group = [r for r in cases if r["condition"] == cond]
            self.assertEqual(len(group), 10)
            self.assertTrue(all(int(r["forward_of_27"]) == 0 for r in group))
            self.assertEqual((sum(r["result"] == "win" for r in group),
                              sum(r["optimal"] == "True" for r in group),
                              sum(bool(r["rewind"]) for r in group),
                              sum(int(r["paths_after_rewind"] or 0) > 0 for r in group),
                              sum(bool(r["lost_again"]) for r in group)), expected)
            choices = [r["final_8F"] for r in group if r["tower"] == "A"]
            self.assertEqual(choices, ["A" if cond == "Hint" else "C"] * 5)

    def test_bilingual_replay_counts(self):
        rows = read_table("replays.csv")
        self.assertEqual(sum(r["source"] == "simulation" for r in rows), 6)
        counts = []
        for r in rows:
            if r["model"] == "gemini-4-hydrogen":
                ns = r["paths_after_each_command"].split(" / ")
                counts.append([ns[i] for i in (0, 1, 2, 6)])
        self.assertEqual(len(counts), 4)
        for lang in ("", "en"):
            page = ROOT / "docs" / lang / "leaderboard/rc5/index.html"
            html = page.read_text(encoding="utf-8")
            cases = re.findall(r"<ol>(.*?)</ol>", html, re.S)
            self.assertEqual([re.findall(r"<b>(\d+)</b>", case) for case in cases], counts)
