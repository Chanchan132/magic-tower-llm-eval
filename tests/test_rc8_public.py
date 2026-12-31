"""Tie the public RC8 paper, Pages data and per-turn exports to replayable games."""
import csv
import json
from pathlib import Path
import unittest

from magic_tower_eval.rc8.host import report
from magic_tower_eval.rc8.pilot import load_bundle
from scripts.rc8_site import p1_rows, repair_rows

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "docs/rc8"


def rows(filename):
    with (PILOT / filename).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class PublishedRC8(unittest.TestCase):
    def test_p1_aggregates_and_bilingual_links(self):
        stem = "RC8-p1-T1-Four-models"
        data = rows(stem + ".csv")
        self.assertEqual(len(data), 36)
        self.assertFalse({"case", "prefix", "path", "prompt", "raw", "command"} & data[0].keys())
        totals = [r for r in data if r["subset"] == "full"]
        fields = ("games", "wins", "task_met", "optimal", "turns", "accepted_turns", "observed_tools")
        self.assertEqual([sum(int(r[k]) for r in totals) for k in fields], [48, 48, 47, 47, 388, 387, 0])
        for r in totals:
            groups = {s["subset"]: s for s in data if s["model"] == r["model"]}
            self.assertEqual(len(groups), 9)
            for k in fields + ("reported_reasoning", "retained", "previous_receipts"):
                self.assertEqual(int(r[k]), int(groups["core"][k]) + int(groups["control"][k]))
            self.assertEqual(int(r["reported_reasoning"]), int(r["first_reasoning"]) + int(r["later_reasoning"]))
        for lang in ("", "en"):
            root = ROOT / "docs" / lang
            page = (root / "leaderboard/rc8/index.html").read_text(encoding="utf-8")
            self.assertIn(p1_rows(ROOT), page)
            self.assertIn('id="p1"', page)
            for ext in ("csv", "html", "pdf"):
                self.assertIn(stem + "." + ext, page)
                self.assertTrue((PILOT / (stem + "." + ext)).is_file())

    def test_replay_and_telemetry(self):
        logs = load_bundle(PILOT / "RC8-p0-replay.zip")
        self.assertEqual(report(logs), json.loads((PILOT / "RC8-All6-report.json").read_text(encoding="utf-8")))
        games = rows("RC8-All6-T1.csv")
        turns = rows("RC8-All6-turns.csv")
        self.assertEqual((len(logs), len(games), len(turns)), (30, 30, 328))
        self.assertEqual([sum(int(g[key]) for g in games)
                          for key in ("登頂", "任務達標", "完整最優", "無效指令", "觀測工具事件")],
                         [30, 29, 28, 0, 0])
        by_checksum = {row["原裁判校驗碼"]: row for row in games}
        for log in logs:
            game = by_checksum.pop(log["checksum"])
            meta, scores = log["execution"], log["scores"]
            key = (meta["model"], log["case"])
            self.assertEqual(key, (game["模型"], game["題號"]))
            self.assertEqual([int(game[k]) for k in ("登頂", "任務達標", "完整最優", "實際改動", "實際重走")],
                             [scores["result"] == "win", scores["task_met"], scores["optimal"],
                              scores["edits"], scores["replay"]])
            group = [r for r in turns if (r["model"], r["case"]) == key]
            self.assertEqual(len(group), len(log["records"]))
            last = {}
            for r, event, raw in zip(group, log["records"], meta["turns"]):
                self.assertEqual((r["command"], r["prompt_hash"], int(r["elapsed_ms"])),
                                 (event["raw"], event["prompt_hash"], raw["elapsed_ms"]))
                self.assertRegex(r["command"], r"^[A-Z0-9 ]{1,30}$")
                usage = raw["usage"]
                for key, field in (("input_tokens", "input_delta"), ("output_tokens", "output_delta")):
                    self.assertEqual(int(r[field]), usage[key] - last.get(key, 0))
                if meta["provider"] == "anthropic":
                    self.assertEqual((r["thinking_delta"], r["counter"], game["全局推理用量"]), ("", "", ""))
                else:
                    counter = r["counter"]
                    self.assertEqual(int(r["thinking_delta"]), usage[counter] - last.get(counter, 0))
                if meta["provider"] == "codex_cli":
                    last = usage
        self.assertFalse(by_checksum)

    def test_comparison_and_page(self):
        table = rows("RC8-Opus-Astra.csv")
        self.assertEqual(len(table), 55)
        self.assertEqual([(r["題號"], r["回合"]) for r in table if r["Opus指令"] != r["Astra指令"]],
                         [("A", "3"), ("A", "4")])
        for lang in ("", "en"):
            page = (ROOT / "docs" / lang / "leaderboard/rc8/index.html").read_text(encoding="utf-8")
            self.assertIn(repair_rows(ROOT), page)
            self.assertIn('id="downloads"', page)
            for filename in ("RC8-p0-replay.zip", "RC8-p0-Auto.zip", "RC8-p0-Claude-API.zip", "RC8-All6-T1.pdf"):
                self.assertIn(filename, page)
