"""Shared, static navigation for Pages. Paths work under a repository prefix."""
from hashlib import sha256
from pathlib import Path
import re

NAV = [
    ("", "首頁"), ("leaderboard", "評測榜單"), ("playground", "互動實驗"),
    ("method", "評測方法"), ("experiments", "研究歷程"), ("contribute", "參與評測"),
]
REPO = "https://github.com/Chanchan132/magic-tower-llm-eval"


# Only local text assets. Leave external links and page filter parameters intact.
_ASSET = re.compile(r'\b(href|src)="((?:[\w.-]+/)*[\w.-]+\.(?:css|js|json|csv))(?:\?v=[\w.-]+)?"')


def version_assets(page: Path, html: str, generated: dict[Path, str]) -> str:
    """Give returning visitors a fresh URL whenever a local dependency changes."""
    def replace(match):
        attr, url = match.groups()
        path = (page.parent / url).resolve()
        # Use the new data even before update_archive has written it. Read
        # text with universal newlines so CRLF checkouts produce the same URL.
        text = generated[path] if path in generated else path.read_text(encoding="utf-8")
        version = sha256(text.encode("utf-8")).hexdigest()[:12]
        return f'{attr}="{url}?v={version}"'

    return _ASSET.sub(replace, html)


def shell(path: Path):
    parts = path.parent.parts
    root = "../" * len(parts) or "./"
    active = parts[0] if parts else ""
    if active in ("play", "v0.10-replay"):
        active = "playground"
    if active in ("records", "profiles", "lab"):
        active = "leaderboard"
    if active == "models":
        active = "experiments"
    links = []
    for route, text in NAV:
        current = ' aria-current="page"' if active == route else ""
        url = root + (route + "/" if route else "")
        links.append(f'        <a href="{url}"{current}>{text}</a>')
    nav = "\n".join(links)
    header = f'''<a class="skip" href="#content">跳至主要內容</a>
<header class="mast">
  <div class="container mast-row">
    <a class="identity" href="{root}"><img src="{root}assets/mark.svg" width="32" height="36" alt="">魔塔評測</a>
    <nav id="sections" aria-label="主要導覽">
{nav}
    </nav>
    <a class="git" href="{REPO}" aria-label="GitHub 專案">
      <svg width="19" height="19" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 .7a11.6 11.6 0 0 0-3.67 22.6c.58.11.79-.25.79-.56v-2.16c-3.23.71-3.91-1.37-3.91-1.37-.53-1.35-1.29-1.71-1.29-1.71-1.05-.73.08-.71.08-.71 1.16.08 1.78 1.2 1.78 1.2 1.04 1.78 2.72 1.27 3.38.97.1-.75.41-1.27.74-1.56-2.58-.3-5.29-1.29-5.29-5.73 0-1.27.45-2.31 1.19-3.12-.12-.3-.51-1.48.11-3.09 0 0 .98-.32 3.2 1.19a11.1 11.1 0 0 1 5.82 0c2.22-1.51 3.19-1.19 3.19-1.19.63 1.61.24 2.79.12 3.09.74.81 1.19 1.85 1.19 3.12 0 4.45-2.72 5.43-5.31 5.72.42.37.79 1.08.79 2.18v3.17c0 .31.21.68.8.56A11.6 11.6 0 0 0 12 .7Z"/></svg>
      <span>GitHub ↗</span>
    </a>
    <button type="button" id="nav-toggle" aria-label="導覽選單" aria-expanded="false" aria-controls="sections"><span></span></button>
  </div>
</header>'''
    footer = f'''<footer class="end">
  <div class="container end-row">
    <a class="identity" href="{root}"><img src="{root}assets/mark.svg" width="25" height="28" alt="">魔塔評測</a>
    <span>Magic Tower LLM Eval</span>
    <nav aria-label="延伸閱讀">
      <a href="{root}models/archive/">歷史分數</a>
      <a href="{REPO}/tree/main/results">原始紀錄 ↗</a>
      <a href="{REPO}/issues">提供回饋 ↗</a>
      <a lang="en" href="{REPO}/blob/main/README.en.md">English ↗</a>
    </nav>
  </div>
</footer>'''
    sections = {"header": header, "footer": footer}
    if len(parts) == 2 and parts[0] == "leaderboard":
        versions = [("", "總覽"), *((f"rc{i}", f"RC{i}") for i in range(1, 9)),
                    ("compare", "六軸比較")]
        items = []
        for slug, label in versions:
            target = "../" + (slug + "/" if slug else "")
            current = ' aria-current="page"' if parts[1] == slug else ""
            items.append(f'<a href="{target}"{current}>{label}</a>')
        query = f"?rc={parts[1][2:]}" if parts[1].startswith("rc") else ""
        if parts[1] == "rc7":
            query = "rc7/"
        records = "#downloads" if parts[1] == "rc8" else f"../../records/{query}"
        items.append(f'<a href="{records}">查紀錄</a>')
        sections["series"] = '<nav class="series" aria-label="RC 版本">' + "".join(items) + "</nav>"
    return sections
