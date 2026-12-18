"""Keep the downloadable RC snapshot and both README score tables tied to the logs."""
import csv
import io
import json
from pathlib import Path
import unittest
from zipfile import ZipFile

from scripts.rc1_study import LABELS, blind_scores

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/rc1-rc2"


class PublishedDataTests(unittest.TestCase):
    def test_download_index_matches_source_checksums_and_reports(self):
        expected = []
        with ZipFile(REPORT / "RC1-RC2-data.zip") as data:
            self.assertIsNone(data.testzip())
            for rc in (1, 2):
                study = ROOT / f"benchmarks/v1.0-RC{rc}/study"
                report = json.loads((study / f"rc{rc}-report.json").read_text(encoding="utf-8"))
                self.assertCountEqual(json.loads(data.read(f"rc{rc}_all.json")), report)
                for path in (study / "logs").rglob("*.json"):
                    run = json.loads(path.read_text(encoding="utf-8-sig"))
                    expected.append((f"rc{rc}", run["checksum"]))
            index = csv.DictReader(io.StringIO(data.read("驗算索引.csv").decode("utf-8-sig")))
            self.assertCountEqual([(r["版本"], r["原始 checksum"]) for r in index], expected)
        with ZipFile(REPORT / "RC1-RC2-audit.xlsx") as book:
            self.assertIsNone(book.testzip())
            self.assertIn("xl/workbook.xml", book.namelist())

    def test_readme_tables_use_paired_11f_scores(self):
        for lang in ("README.md", "README.en.md"):
            text = (ROOT / lang).read_text(encoding="utf-8")
            for model, data in blind_scores(ROOT).items():
                with self.subTest(lang=lang, model=model):
                    line, = [s for s in text.splitlines() if s.startswith(f"| {LABELS[model]} · ")]
                    columns = [v.strip() for v in line.split("|")]
                    fields = ("N_11f_of_27", "V_11f_of_27", "blind_wcr_points", "final_11f_pct")
                    self.assertEqual(columns[2:6], [data[key] or "—" for key in fields])
