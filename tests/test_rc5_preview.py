"""Keep the RC5 public snapshot de-identified and separate from the leaderboard."""
import csv
import json
from pathlib import Path
import re
import unittest

from scripts.rc5_study import outputs, profile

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
        self.assertEqual((len(runs), len(cases), len(index)), (36, 36, 36))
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
        for cond, expected in [("Hint", (6, 3, 11, 9, 2)), ("Hint+", (10, 5, 12, 11, 1)),
                               ("Full", (12, 11, 12, 12, 0))]:
            group = [r for r in cases if r["condition"] == cond]
            self.assertEqual(len(group), 12)
            self.assertTrue(all(int(r["forward_of_27"]) == 0 for r in group))
            self.assertEqual((sum(r["result"] == "win" for r in group),
                              sum(r["optimal"] == "True" for r in group),
                              sum(bool(r["rewind"]) for r in group),
                              sum(int(r["paths_after_rewind"] or 0) > 0 for r in group),
                              sum(bool(r["lost_again"]) for r in group)), expected)
            choices = [r["final_8F"] for r in group if r["tower"] == "A"]
            self.assertCountEqual(choices, {"Hint": "AAAAAC", "Hint+": "CCCCCC", "Full": "BBCCCC"}[cond])
            self.assertEqual(sum(r["delay"] == "0" for r in group), 12 if cond == "Full" else 0)

    def test_displays_are_generated_from_public_cases(self):
        data, matrix = outputs(ROOT)
        self.assertEqual(matrix.count("data-run="), 36)
        self.assertEqual((ROOT / "docs/leaderboard/rc5/data.js").read_text(encoding="utf-8"), data)
        for lang in ("", "en"):
            directory = ROOT / "docs" / lang / "leaderboard"
            page = (directory / "rc5/index.html").read_text(encoding="utf-8")
            self.assertEqual(page.count("data-run="), 36)
            self.assertIn('id="sensitivity"', page)
            self.assertIn('id="radar-condition"', (directory / "compare/index.html").read_text(encoding="utf-8"))
        cases = read_table("cases.csv")
        def axes(model, cond):
            return profile([r for r in cases if r["model"] == model and r["condition"] == cond])
        self.assertEqual(axes("gemini-4-hydrogen", "Hint"), [[0,2],[0,1],[1,1],[0,0],[0,2],[0,2]])
        self.assertEqual(axes("gemini-helium", "Full"), [[2,2],[1,2],[2,2],[2,2],[2,2],[1,2]])
        self.assertEqual(profile(cases), [[12,36],[27,35],[32,35],[28,31],[28,36],[19,36]])

    def test_command_trace_and_simulations_are_separate(self):
        runs = json.loads((STUDY / "runs.json").read_text(encoding="utf-8"))
        trace = read_table("traces.csv")
        self.assertEqual(len(trace), 658)
        self.assertEqual([s["command"] for s in trace], [cmd for r in runs for cmd in r["commands"]])
        self.assertEqual(sum(s["command"] == "INVALID" for s in trace), 4)
        timing = read_table("timing-counterfactuals.csv")
        self.assertEqual(len(timing), 23)
        self.assertEqual(sum(int(d["removed_valid_steps"]) for d in timing), 54)
        self.assertTrue(all(d["same_path"] == "True" and d["observed_location"] in ("14", "14E")
                            and d["new_location"] == "11" for d in timing))
        probes = read_table("helium-counterfactuals.csv")
        self.assertCountEqual([d["hp"] for d in probes], ["1", "2"])
        self.assertTrue(all(d["changes"] == "2" and d["replay"] == "5" for d in probes))
        self.assertTrue(all(d["experiment"] == "referee_simulation" for d in probes + timing))
        summary = read_table("summary.csv")
        self.assertEqual([(r["wins"], r["optimal"]) for r in summary if r["tower"] == "All"],
                         [("6", "3"), ("10", "5"), ("12", "11")])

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
