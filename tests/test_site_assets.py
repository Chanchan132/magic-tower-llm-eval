"""A new Pages document must not silently reuse incompatible cached assets."""
from pathlib import Path
import re
import tempfile
import unittest

from scripts.site_components import version_assets
from scripts.update_archive import ROOT


class AssetVersionTests(unittest.TestCase):
    def test_published_pages_keep_one_current_shared_stylesheet(self):
        docs = ROOT / "docs"
        urls = set()
        for page in docs.rglob("index.html"):
            html = page.read_text(encoding="utf-8")
            if "<!-- header:start -->" not in html:
                continue
            match = re.search(r'href="(?:\.\./)*(site\.css\?v=[0-9a-f]{12})"', html)
            self.assertIsNotNone(match, str(page))
            urls.add(match[1])
            self.assertEqual(version_assets(page, html, {}), html, str(page))
        self.assertEqual(len(urls), 1)

    def test_updating_asset_changes_only_its_own_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            page = root / "models" / "index.html"
            page.parent.mkdir()
            style = root / "site.css"
            data = page.parent / "runs.json"
            style.write_bytes(b"one\r\n")
            data.write_bytes(b"[]")
            html = ('<link href="../site.css"><a href="runs.json">Download</a>'
                    '<a href="https://example.org/code.js">External</a><a href="../?v=v0.13">Home</a>')
            first = version_assets(page, html, {})
            self.assertIn('href="runs.json?v=', first)
            self.assertIn('href="https://example.org/code.js"', first)
            self.assertIn('href="../?v=v0.13"', first)
            style.write_bytes(b"one\n")
            self.assertEqual(version_assets(page, first, {}), first)
            style.write_bytes(b"two\n")
            second = version_assets(page, first, {})
            self.assertNotEqual(first, second)
            self.assertEqual(first.split(">", 1)[1], second.split(">", 1)[1])
            # Newly generated runs must be used in a single update, even if
            # the previous JSON is still on disk.
            third = version_assets(page, second, {data: "[1]"})
            self.assertNotEqual(second, third)
            data.write_bytes(b"[1]")
            self.assertEqual(version_assets(page, third, {}), third)
