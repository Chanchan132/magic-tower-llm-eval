"""Provenance and semantics of the RC6.2 projections, independent of the HTML."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import unittest

from scripts import rc62

DOCS = Path(__file__).resolve().parents[1] / "docs"


def read(name):
    return (DOCS / name).read_text(encoding="utf-8")


class ProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads(read("profiles/data.json"))
        cls.traces = {t["id"]: t for t in json.loads(read("lab/traces.json"))}
        cls.boards = {}
        for url in {t["board"] for t in cls.traces.values()}:
            text = read("lab/" + url.split("?")[0])
            if not url.endswith("?v=" + sha256(text.encode()).hexdigest()[:12]):
                raise ValueError("Wrong board version")
            cls.boards[url] = json.loads(text)

    def test_published_order_and_provenance(self):
        csv_rows = list(csv.DictReader(read("records/records.csv").splitlines()))
        self.assertEqual(len(self.rows), 551)
        self.assertEqual(len({r["model"] for r in self.rows}), 8)
        self.assertEqual(Counter(r.get("outcome", r["track"]) for r in self.rows),
                         dict(win=363, dead=10, invalid=2, diagnosis=116, simulation=60))
        for i, (row, old) in enumerate(zip(self.rows, csv_rows, strict=True), 1):
            self.assertEqual(row["id"], i)
            self.assertEqual(i in self.traces, bool(old["outcome"]))
            self.assertFalse({"raw", "command", "prompt_hashes", "error", "scores"} & row.keys())
            for key, source in (("file", "source_file"), ("line", "source_row"), ("tape", "replay_id"),
                                ("joint", "diagnosis_joint"), ("exact", "simulation_exact")):
                self.assertEqual(str(row.get(key, "")), old[source])
            for key in ("model", "seed", "case", "effort", "trial", "track", "condition", "outcome",
                        "submissions", "invalid_inputs", "rewind", "replay", "budget"):
                self.assertEqual(str(row.get(key, "")), old[key])

    def test_timeline_and_endpoints(self):
        self.assertEqual(len(self.boards), 20)
        self.assertEqual(len(self.traces), 375)
        submissions = 0
        for i, trace in self.traces.items():
            row = self.rows[i-1]
            data = self.boards[trace["board"]]
            given = data["cut"] if row["track"] != "self" else 0
            frames = trace["frames"]
            self.assertEqual(len(frames), 1 + given + row["submissions"])
            submissions += row["submissions"]
            if given:
                self.assertEqual([f[1] for f in frames[1:given+1]], trace["opening"])
            self.assertEqual(sum(f[1] == "INVALID" for f in frames), row["invalid_inputs"])
            if row.get("first_lost") is not None:
                first = next(f for f in frames if f[3] == 0)
                self.assertEqual(str(row["first_lost"]), first[0])
            for slot, cmd, step, after in row.get("asks", []):
                self.assertEqual(frames[step][:2], [slot, cmd])
                self.assertEqual(frames[step][2:], frames[step-1][2:])
                self.assertEqual(after, any(f[1].startswith("R") for f in frames[:step]))
            if trace["opening"]:
                for k in ("edits", "replay"):
                    self.assertTrue(rc62.follow(data, trace[k]).startswith("W"))
            final = rc62.follow(data, trace["final"])
            if row["outcome"] == "invalid":
                self.assertIsNone(frames[-1][3])
                self.assertIsInstance(final, int)
            else:
                self.assertEqual(final, rc62.terminal(row["outcome"], [row["hp"]]))
        self.assertEqual(submissions, 3416)

    def test_black_tower_against_independent_player(self):
        text = read("replay/tapes.js").split("window.TOWER_TAPES=")[1]
        runs = json.loads(text.strip().removesuffix(";"))["runs"]
        total = 0
        for row in self.rows:
            if "tape" not in row:
                continue
            tape = runs[row["tape"]]
            frames = self.traces[row["id"]]["frames"][1:]
            for actual, ref in zip(frames, tape["frames"], strict=True):
                # The player marks the submission slot. The lab labels a rewind by its target.
                slot = ref[1].split()[0][1:] if ref[1].startswith("R") else ref[0]
                self.assertEqual(actual, [slot, ref[1], ref[2], ref[9]])
                total += 1
        self.assertEqual(total, 1109)

    @unittest.skipUnless(shutil.which("node"), "Node.js optional for the browser evaluator")
    def test_browser_evaluator(self):
        subprocess.run(["node", str(Path(__file__).with_name("rc62.js"))], check=True)
