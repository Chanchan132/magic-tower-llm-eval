"""Verify both GitHub Pages trees, including links under the repository prefix."""
import html
from pathlib import Path
import re
import unittest
from urllib.parse import urljoin, urlsplit

from scripts.site_components import version_assets
from scripts.site_i18n import BASE, HAN, PICKER, phrase

DOCS = Path(__file__).resolve().parents[1] / 'docs'


class LanguageTests(unittest.TestCase):
    def test_translation_required(self):
        with self.assertRaisesRegex(ValueError, "Missing English copy"):
            phrase("新段落尚未翻譯")
        self.assertEqual(phrase("R5 ALLOC 1 1 0"), "R5 ALLOC 1 1 0")

    def test_every_page_has_matching_switch_and_anchors(self):
        pages = {p.relative_to(DOCS) for p in DOCS.rglob("index.html")}
        original = {p for p in pages if p.parts[0] != "en"}
        self.assertEqual(pages - original, {Path("en") / p for p in original})
        for p in sorted(original):
            with self.subTest(page=p):
                route = p.as_posix().removesuffix("index.html")
                zh = (DOCS / p).read_text(encoding="utf-8")
                en = (DOCS / "en" / p).read_text(encoding="utf-8")
                self.assertEqual(re.findall(' id="([^"]+)"', zh), re.findall(' id="([^"]+)"', en))
                visible = re.sub(r'<!--.*?-->|<script\b.*?</script>|<style\b.*?</style>|<[^>]*>',
                                 '', PICKER.sub('', en), flags=re.S)
                self.assertNotRegex(visible, HAN)
                for text, lang, current, other in (
                    (zh, "zh-Hant", BASE + route, BASE + "en/" + route),
                    (en, "en", BASE + "en/" + route, BASE + route)
                ):
                    self.assertIn(f'<html lang="{lang}">', text)
                    self.assertIn(f'rel="canonical" href="{current}"', text)
                    self.assertIn(f'hreflang="en" href="{BASE}en/{route}"', text)
                    self.assertIn(f'hreflang="zh-Hant" href="{BASE}{route}"', text)
                    links = re.findall(r'id="language-link" href="([^"]*)"', text)
                    self.assertEqual([urljoin(current, link) for link in links], [other])

    def test_links_stay_in_language_and_land_on_valid_anchors(self):
        for page in DOCS.rglob('index.html'):
            current = BASE + page.relative_to(DOCS).as_posix().removesuffix('index.html')
            text = PICKER.sub('', page.read_text(encoding='utf-8'))
            for link in re.findall(r'<a\\b[^>]*?href="([^"]+)"', text):
                target = urljoin(current, html.unescape(link))
                if not target.startswith(BASE):
                    continue
                u = urlsplit(target[len(BASE):])
                dest = DOCS / u.path
                if dest.is_dir():
                    dest /= 'index.html'
                self.assertTrue(dest.is_file(), f'{page} links to missing {target}')
                if dest.name == 'index.html':
                    self.assertEqual(page.is_relative_to(DOCS / 'en'),
                                     dest.is_relative_to(DOCS / 'en'), target)
                    if u.fragment:
                        self.assertIn(f'id="{u.fragment}"', dest.read_text(encoding='utf-8'), target)

    def test_same_data_and_current_assets(self):
        for en in (DOCS / 'en').rglob('index.html'):
            zh = DOCS / en.relative_to(DOCS / 'en')
            refs = []
            for page in [zh, en]:
                text = page.read_text(encoding='utf-8')
                self.assertTrue(version_assets(page, text, {}) == text, page)
                assets = set()
                for url in re.findall(r'(?:href|src)="([^"]+)"', text):
                    u = urlsplit(url)
                    if u.scheme or u.netloc or not u.path or u.path.endswith('/'):
                        continue
                    dest = (page.parent / u.path).resolve()
                    self.assertTrue(dest.is_file(), f'{page} links to missing {url}')
                    assets.add((dest, u.query))
                refs.append(assets)
            self.assertEqual(*refs, str(en))
