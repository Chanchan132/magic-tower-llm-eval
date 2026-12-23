"""Create an offline, standalone player from the GitHub Pages source."""
import argparse
from pathlib import Path
import re

DOCS = Path(__file__).resolve().parents[1] / 'docs'


def export():
    base = DOCS / 'replay'
    page = (base / 'index.html').read_text(encoding='utf-8')
    page = re.sub(r'<!-- locales:start -->.*?<!-- locales:end -->', '', page, flags=re.S)
    page = re.sub(r'<!-- switch:start -->.*?<!-- switch:end -->', '<div class="language"></div>', page, flags=re.S)
    if 'class="language"' not in page:
        page = page.replace('<a class="git"', '<div class="language"></div><a class="git"')
    head = '<style>' + (base / 'player.css').read_text(encoding='utf-8') + '</style>'
    page = re.sub(r'<link rel="stylesheet" href="player.css[^"]*">', lambda _: head, page)
    page = page.replace('</head>', '<script>window.TOWER_OFFLINE=true;</script></head>')
    def script(m):
        code = (base / m[1]).read_text(encoding='utf-8')
        if '</script' in code.lower():
            raise ValueError(m[1])
        return '<script>' + code + '</script>'
    return re.sub(r'<script src="([a-z]+\.js)[^"]*"></script>', script, page)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(export(), encoding='utf-8')
