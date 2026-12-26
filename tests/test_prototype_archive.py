"""Integrity checks for the two offline Bot studies. No optional dependencies."""
import gzip
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts import verify_prototypes as prototype


class PrototypeArchive(unittest.TestCase):
    def test_published_inventories(self):
        self.assertEqual(prototype.verify_files(prototype.RC5), 11)
        self.assertEqual(prototype.verify_files(prototype.RC6), 15)

    def test_missing_added_duplicate_and_modified_files_fail(self):
        with TemporaryDirectory() as root:
            folder = Path(root)
            path = folder / "evidence/games.csv"
            path.parent.mkdir()
            text = b"seed\n4259\n"
            manifest = folder / "SHA256SUMS.txt"
            entry = f"{sha256(text).hexdigest()}  evidence/games.csv\n"
            manifest.write_text(entry, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing .*games.csv"):
                prototype.verify_files(folder)
            path.write_bytes(text)
            self.assertEqual(prototype.verify_files(folder), 1)
            manifest.write_text(entry * 2, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate entry"):
                prototype.verify_files(folder)
            manifest.write_text(entry, encoding="utf-8")
            path.write_bytes(b"seed\n4203\n")
            with self.assertRaisesRegex(ValueError, "Checksum mismatch"):
                prototype.verify_files(folder)
            extra = folder / "holdout/extra.csv"
            extra.parent.mkdir()
            extra.write_bytes(text)
            with self.assertRaisesRegex(ValueError, "unexpected .*extra.csv"):
                prototype.verify_files(folder)

    def test_rebuilt_logs_compare_csv_bytes_independent_of_gzip_metadata(self):
        with TemporaryDirectory() as root:
            expected = Path(root) / "games.csv.gz"
            actual = Path(root) / "rerun.csv.gz"
            data = b"seed\n" + b"4259\n" * 220_000
            expected.write_bytes(gzip.compress(data, mtime=100))
            actual.write_bytes(gzip.compress(data, mtime=200))
            self.assertNotEqual(expected.read_bytes(), actual.read_bytes())
            prototype.compare(actual, expected)
            for bad in (data[:-1], data + b"4203\n"):
                actual.write_bytes(gzip.compress(bad))
                with self.assertRaisesRegex(ValueError, "Reproduction mismatch"):
                    prototype.compare(actual, expected)
