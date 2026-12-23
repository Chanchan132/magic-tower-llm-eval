"""Keep case-level entry points bound to the actual evidence in the player."""
import html
import json
import re
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from scripts.rc5_study import MODELS

DOCS = Path(__file__).resolve().parents[1] / 'docs'


def data(path, var):
    text = (DOCS / path).read_text(encoding='utf-8')
    return json.loads(text.split(var, 1)[1].strip().removesuffix(';'))


def recording_ids(url):
    parts = urlsplit(html.unescape(url))
    if parts.path != '../../replay/':
        raise AssertionError(f'Not a replay URL: {url}')
    q = parse_qs(parts.query)
    return tuple(int(q[k][0]) for k in ('left', 'right') if k in q)


class ReplayLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = data('replay/tapes.js', 'window.TOWER_TAPES=')['runs']

    def test_rc5_matrix(self):
        matrix = data('leaderboard/rc5/data.js', 'window.RC5 =')['runs']
        self.assertEqual({row['replay_id'] for row in matrix}, set(range(30)))
        for row in matrix:
            run = self.runs[row['replay_id']]
            self.assertEqual((run['model'], run['side'], run['cond']),
                             (MODELS[row['model']], row['tower'], row['condition']))
            self.assertEqual([f[1] for f in run['frames']], row['commands'])

    def test_rc6_pair_links(self):
        for lang in ('', 'en'):
            text = (DOCS / lang / 'leaderboard/rc6/index.html').read_text(encoding='utf-8')
            rows = re.findall(r'<details class="p-case">(.*?)</details>', text, re.S)
            self.assertEqual(len(rows), 10)
            seen = set()
            for j, row in enumerate(rows):
                links = re.findall(r'data-replay href="([^"]+)"', row)
                self.assertEqual(len(links), 3)
                a, b, pair = map(recording_ids, links)
                self.assertEqual(a + b, pair)
                self.assertEqual(len(pair), 2)
                seen.update(pair)
                for i, cond in zip(pair, ('Menu-3', 'Effect')):
                    r = self.runs[i]
                    self.assertIn(f'<span>{r["model"]}</span>', row)
                    self.assertEqual((r['cond'], r['side']), (cond, 'A' if j < 5 else 'B'))
            self.assertEqual(seen, set(range(30, 50)))

    def test_two_featured_clips_in_both_languages(self):
        for lang in ('', 'en'):
            for version, pair, step, commands in [
                (5, (0, 10), 11, ['R2 C', 'R2 C']), (6, (31, 33), 10, ['C', 'A'])
            ]:
                page = DOCS / lang / f'leaderboard/rc{version}/index.html'
                text = page.read_text(encoding='utf-8')
                link, = re.findall(r'class="replay-strip" data-replay href="([^"]+)"', text)
                self.assertEqual(recording_ids(link), pair)
                self.assertEqual(parse_qs(urlsplit(html.unescape(link)).query)['step'], [str(step)])
                self.assertEqual([self.runs[i]['frames'][step - 1][1] for i in pair], commands)
                self.assertIn('replay/embed.js?v=', text)
                self.assertIn('replay/embed.css?v=', text)
