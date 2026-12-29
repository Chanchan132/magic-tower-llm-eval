"""Rebuild the RC7 development tables offline, separate from the RC1–RC6 archive."""
import csv
from pathlib import Path
import unittest

from magic_tower_eval import execution
from magic_tower_eval.rc1.protocol import strict_json
from magic_tower_eval.rc7.cli import read_logs
from magic_tower_eval.rc7.host import report

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "reports/rc7-p0"
STUDY = ROOT / "benchmarks/v1.0-RC7/study"


def read(name):
    return strict_json((STUDY / name).read_text(encoding="utf-8"))


def ordered(rows):
    return {(r["model"], r["stage"]): dict(r, cases=sorted(
        r["cases"], key=lambda c: (c["case"], c.get("world")))) for r in rows}


class PublicPilot(unittest.TestCase):
    def test_replay_and_usage(self):
        logs = list(read_logs([STUDY / "runs.json"]))
        audit = read("audit.json")
        self.assertEqual(len(logs), 100)
        self.assertEqual(sum(len(log["records"]) for log in logs), 221)
        self.assertEqual(sum(log["stage"] == "game" for log in logs), 20)
        rebuilt = report(logs)
        self.assertEqual(len(rebuilt), 10)
        tables = read("questions-verified.json") + read("games-corrected.json")
        self.assertEqual(ordered(rebuilt), ordered(tables))

        with (DATA / "RC7-100.csv").open(encoding="utf-8-sig", newline="") as stream:
            rows = {r["紀錄校驗碼"]: r for r in csv.DictReader(stream)}
        replacement, = audit["public_redactions"]
        self.assertIn(replacement["source"], rows)
        self.assertEqual(len(rows), 100)
        for log in logs:
            self.assertTrue(all(r["raw"] == r["command"] for r in log["records"]))
            key = log["checksum"]
            if key == replacement["public"]:
                event = log["records"][replacement["turn"]-1]
                self.assertFalse(event["accepted"])
                self.assertEqual(event["command"], "INVALID")
                key = replacement["source"]
            row = rows.pop(key)
            self.assertEqual(row["題號"], log["case"])
            self.assertEqual(row["紀錄標籤"], execution.identity(log)[0])
            ms, counts, usage = execution.telemetry(log)
            self.assertEqual((int(row["總毫秒"]), int(row["工具事件"])), (ms, sum(counts)))
            for k, value in execution.conversation_usage(log["execution"]["provider"], usage).items():
                self.assertEqual(int(row[k]), value)
        self.assertFalse(rows)

    def test_p1_summary_only(self):
        public = ROOT / "benchmarks/v1.0-RC7"
        data = strict_json((public / "p1-audit.json").read_text(encoding="utf-8"))
        self.assertEqual(set(data), {"bank", "plan", "towers", "cases", "worlds", "replays",
                                     "shortcuts", "pairs", "references", "passed"})
        self.assertEqual((data["towers"], data["cases"], data["worlds"]), (24, 96, 384))
        self.assertEqual(sum(r["n"] for g in data["references"].values() for r in g.values()), 2304)
        self.assertTrue(data["passed"])
        self.assertLess(max(data["shortcuts"].values()), 48 * 0.90)
        for key in ("bank", "plan"):
            self.assertIn(data[key], (public / "p1.md").read_text(encoding="utf-8"))
