"""Build English Pages from the same verified HTML, preserving links and run data."""
import html
import json
from pathlib import Path
import posixpath
import re
from urllib.parse import urlsplit

from scripts.site_components import version_assets

BASE = 'https://chanchan132.github.io/magic-tower-llm-eval/'
EN = json.loads(Path(__file__).with_name('en.json').read_text(encoding='utf-8'))
HAN = re.compile(r'[\u3400-\u9fff]')
# Variable labels on score tables, including generated accessible link descriptions.
FIELDS = {
    '鹽望塔主塔': 'Saltwatch', '鐵脊塔': 'Iron Ridge', '雙鑰塔': 'Twin Keys', '鎖匣塔': 'Lockbox',
    '11F 接盤': '11F handoff', '1F 盲玩': '1F blind', '回溯後登頂': 'Recovered', '首輪登頂': 'Direct',
    '直通': 'Direct', '戰敗': 'Loss', '主動結束': 'Stopped', '最晚可救': 'latest repair',
    '回溯前可直通': 'forward win available', '直走': 'Continue', ' 回合': ' turns',
    '開啟原始紀錄': 'open log', '開啟逐局紀錄': 'open log', '勝率': 'chance',
    '種子': 'Seed', '各模型的喝藥樓層和終局結果': 'potion timing and results', '喝藥': 'potion',
    '保留': 'kept', ' 步（上限 ': ' (max ', 'A 塔（純攻防）': 'A (attack and armor)',
    'B 塔（含爆擊）': 'B (with crits)', '局（普普普爆）': '(N N N C)', '局（普普爆）': '(N N C)',
    '局（普普普普）': '(N N N N)', ' 戰敗': ' loss',
}
PUNCT = str.maketrans({'。': '.', '，': ', ', '、': ', ', '（': ' (', '）': ')', '：': ' · ', '｜': ' · ', '　': ' '})
HEAD = re.compile(r'<!-- locales:start -->.*?<!-- locales:end -->\n?', re.S)
PICKER = re.compile(r'<!-- switch:start -->.*?<!-- switch:end -->', re.S)
# Work only on visible copy and descriptive attributes. Never translate URLs,
# commands, CSS, script source or inline JSON with the prose catalogue.
BLOCKS = re.compile(r'<!--.*?-->|<script\b.*?</script>|<style\b.*?</style>|<[^>]*>|[^<]+', re.S)
ATTRS = re.compile(r'\b(alt|aria-label|title|content)="([^"]*)"')
URLS = re.compile(r'\b(href|src)="([^"]+)"')


def phrase(raw):
    key = html.unescape(raw.strip())
    if not key:
        return raw
    if key in EN:
        out = EN[key]
    else:
        out = re.sub(r'鐘 (\d+) 下', lambda m: m[1] + (' ring' if m[1] == '1' else ' rings'), key)
        out = re.sub(r'最高 (\d+) HP', r'\1 HP max', out)
        if HAN.search(out):
            for name in sorted(FIELDS, key=len, reverse=True):
                out = out.replace(name, FIELDS[name])
        out = out.translate(PUNCT)
        if HAN.search(out):
            raise ValueError(f'Missing English copy in scripts/en.json: {key}')
        if out == key:
            return raw
    return raw.replace(raw.strip(), html.escape(out, quote=True), 1)


def english(text, route):
    def render(m):
        part = m[0]
        if part.startswith(('<!--', '<script', '<style')):
            return part
        if part.startswith('<'):
            return ATTRS.sub(lambda a: f'{a[1]}="{phrase(a[2])}"', part)
        return phrase(part)

    def assets(m):
        # Relative page links work unchanged because /en/ mirrors the routes.
        u = urlsplit(m[2])
        if u.scheme or u.netloc or not u.path or u.path.endswith('/'):
            return m[0]
        path = posixpath.normpath(posixpath.join(route, u.path))
        relative = posixpath.relpath(path, posixpath.join('en', route))
        return f'{m[1]}="{u._replace(path=relative).geturl()}"'

    text = text.replace('<html lang="zh-Hant">', '<html lang="en">')
    text = text.replace('不代表還有路<span>。</span>', '不代表還有路<span>?</span>')
    text = text.replace('>English ↗</a>', '>English README ↗</a>')
    text = ''.join(render(m) for m in BLOCKS.finditer(text))
    # A space that separates CJK prose from a command can precede a period
    # or follow an opening parenthesis once that prose has been translated.
    text = re.sub(r'(</(?:code|strong)>) +([.,])', r'\1\2', text)
    text = text.replace('( <code>', '(<code>')
    return URLS.sub(assets, text)


def bilingual(path, text, generated):
    """Return both language versions, even when generating from a clean checkout."""
    docs = next(parent for parent in path.parents if parent.name == 'docs')
    rel = path.relative_to(docs)
    route = rel.parent.as_posix() + '/' if rel.parent.parts else ''
    text = HEAD.sub('', PICKER.sub('', text))
    for en in (False, True):
        dest = docs / 'en' / rel if en else path
        root = '../' * (len(rel.parent.parts) + int(en))
        page = english(text, route) if en else text
        url = BASE + ('en/' if en else '') + route
        head = f'''<!-- locales:start -->
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="zh-Hant" href="{BASE}{route}">
<link rel="alternate" hreflang="en" href="{BASE}en/{route}">
<link rel="alternate" hreflang="x-default" href="{BASE}{route}">
<link rel="stylesheet" href="{root}language.css">
<script defer src="{root}language.js"></script>
<!-- locales:end -->
'''
        page = page.replace('</head>', head + '</head>')
        choices = []
        for active, lang, caption, name, prefix in (
            (not en, 'zh-Hant', '繁中', '繁體中文', ''), (en, 'en', 'EN', 'English', 'en/')
        ):
            if active:
                choices.append(f'<span aria-current="true" lang="{lang}">{caption}</span>')
            else:
                link = root + prefix + route
                choices.append(f'<a id="language-link" href="{link}" lang="{lang}" hreflang="{lang}" aria-label="{name}">{caption}</a>')
        picker = '<!-- switch:start --><div class="language" role="group" aria-label="' + (
            'Language' if en else '語言') + '">' + ''.join(choices) + '</div><!-- switch:end -->'
        if route in ('play/', 'v0.10-replay/'):
            element = '<div class="top">' if route == 'play/' else '<nav class="navline"'
            end = '</div>' if route == 'play/' else '</nav>'
            i = page.index(end, page.index(element))
        else:
            i = page.index('<a class="git"')
        page = page[:i] + picker + page[i:]
        yield dest, version_assets(dest, page, generated)
