"""The public CSV, analysis CLI and replay links must refer to the same tasks."""
from collections import Counter
from contextlib import chdir, redirect_stderr, redirect_stdout
import csv
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from magic_tower_eval import records, release
from magic_tower_eval.cli import main
from magic_tower_eval.published import CONDITIONS
from scripts.rc5_study import MODELS

ROOT = Path(__file__).resolve().parents[1]
DOWNLOAD = ROOT / "docs/records/records.csv"


class PublishedRecords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with DOWNLOAD.open(encoding="utf8", newline="") as stream:
            cls.rows = list(csv.DictReader(stream))

    def invoke(self, status, *args):
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            self.assertEqual(main(list(map(str, args))), status, output.getvalue())
        return output.getvalue()

    def test_download_is_reproducible_offline_from_all_six_sources(self):
        with chdir(ROOT):
            output = self.invoke(0, "records", "--published", "--format", "csv")
        self.assertEqual(output, DOWNLOAD.read_text(encoding="utf8"))
        self.assertEqual(Counter(row["version"] for row in self.rows),
                         {records.VERSIONS[i]: n for i, n in enumerate((112, 25, 24, 330, 36, 24), 1)})
        self.assertEqual(sum(bool(r["outcome"]) for r in self.rows), 375)
        self.assertEqual(sum(bool(r["diagnosis_joint"]) for r in self.rows), 116)
        self.assertEqual(sum(bool(r["simulation_exact"]) for r in self.rows), 60)
        self.assertTrue(all(sum(bool(r[k]) for k in ("outcome", "diagnosis_joint", "simulation_exact")) == 1
                            for r in self.rows))

    def test_origins_and_tape_ids_include_late_additions(self):
        tapes = (ROOT / "docs/replay/tapes.js").read_text(encoding="utf8")
        runs = json.loads(tapes.split("window.TOWER_TAPES=")[1].strip().removesuffix(";"))["runs"]
        linked = []
        tables = {}
        for row in self.rows:
            path = ROOT / row["source_file"]
            self.assertTrue(path.is_file() and path.resolve().is_relative_to(ROOT))
            self.assertNotIn("evidence", path.parts)
            if path not in tables:
                if path.suffix == ".csv":
                    with path.open(encoding="utf-8-sig", newline="") as f:
                        tables[path] = list(csv.DictReader(f))
                else:
                    data = records.read(path)
                    tables[path] = data if isinstance(data, list) else [data]
            raw = tables[path][int(row["source_row"]) - 1]
            self.assertEqual(row["model"], raw["model"])
            self.assertEqual(row["case"], raw.get("case", raw.get("tower")))
            if row["replay_id"]:
                tape = int(row["replay_id"])
                linked.append(tape)
                run = runs[tape]
                rc = 5 if row["version"] == records.VERSIONS[5] else 6
                self.assertEqual((run["model"], run["side"], CONDITIONS[rc][run["cond"]]),
                                 (MODELS[row["model"]], row["case"], row["condition"]))
                self.assertEqual(len(run["frames"]), int(row["submissions"]))
        self.assertCountEqual(linked, range(60))
        self.assertEqual(sum(r["seed"] == "5303" for r in self.rows), 110)

    def test_bilingual_indexes_match_the_browser_download(self):
        # The Pages reader splits a controlled projection on commas and newlines.
        # Private CLI exports can contain quoted fields and are tested separately.
        text = DOWNLOAD.read_text(encoding="utf-8")
        self.assertNotIn('"', text)
        self.assertEqual(len(text.splitlines()), 1 + len(self.rows))
        counts = Counter(r["version"] for r in self.rows)
        for lang, prefix in (("README.md", ""), ("README.en.md", "en/")):
            page = (ROOT / lang).read_text(encoding="utf-8")
            url = f"https://chanchan132.github.io/magic-tower-llm-eval/{prefix}records/"
            self.assertIn(f"]({url})", page)
            self.assertIn("](docs/records/records.csv)", page)
            for rc, version in records.VERSIONS.items():
                self.assertIn(f"[{counts[version]}]({url}?rc={rc})", page)

    def test_reject_ambiguous_inputs_and_partial_exports(self):
        with TemporaryDirectory() as temp, chdir(temp):
            for command, status in (("verify", 1), ("records", 2)):
                for args in ((), ("--published", ".")):
                    self.assertIn("--published", self.invoke(status, command, *args))
            self.assertIn("runs.json", self.invoke(1, "verify", "--published"))
            source = ROOT / release.ARCHIVES[3].path
            lines = source.read_text(encoding="utf8").splitlines()[:2]
            for broken in [lines[0].replace("commands", "renamed"), lines[0] + ",hp",
                           "\n".join(lines) + ",extra"]:
                Path("cases.csv").write_text(broken, encoding="utf8")
                self.assertIn("cases.csv", self.invoke(1, "verify", "."))
                self.invoke(2, "records", ".", "--out", "partial.json")
                self.assertFalse(Path("partial.json").exists())

    def test_duplicate_and_submission_drift_checks(self):
        rows = [dict(r, submissions=int(r["submissions"])) for r in self.rows
                if r["version"] == records.VERSIONS[3]]
        release.check_archive(3, rows)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            release.check_archive(3, rows[:-1] + rows[:1])
        with self.assertRaisesRegex(ValueError, "submissions"):
            release.check_archive(3, rows[1:] + [dict(rows[0], submissions=0)])

    def test_custom_export_omits_private_fields_and_neutralizes_formula_labels(self):
        row = dict.fromkeys(release.FIELDS)
        row.update(model=' =1+2,"name"', submissions=0, scores={"exact": False, "raw": "private"})
        text = release.as_csv([release.Entry(row)])
        self.assertNotIn("private", text)
        data, = csv.DictReader(StringIO(text))
        self.assertEqual(data["model"], "'" + row["model"])
        self.assertEqual((data["submissions"], data["simulation_exact"], data["outcome"]), ("0", "False", ""))
