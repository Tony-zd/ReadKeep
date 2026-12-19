from pathlib import Path
import json

root = Path(__file__).resolve().parents[2]
src = root / "docs/design/ReadKeep完整交互原型-2026-12-19.html"
out = root / ".scratch/parse-eval/views"
out.mkdir(parents=True, exist_ok=True)

html = src.read_text(encoding="utf-8")

views = {
    "shelf": "",
    "reader": "openReader('a1');",
    "capture": "openSheet('capture');",
    "parsefail": "startParse('https://36kr.com/p/3397662549377538');",
    "parsing": "startParse('https://sspai.com/post/89566');",
    "notes": "setTab('notes');",
    "settings": "setTab('settings');",
    "search": "setTab('search');S.q='离线';renderApp();",
    "info": "openSheet('info','a1');",
    "typepanel": "openReader('a1');document.getElementById('typePanel').classList.add('on');",
    "darkreader": "setTheme('dark');openReader('a1');",
}

for name, init in views.items():
    inject = "<script>window.addEventListener('load',function(){" + init + "});</script>"
    idx = html.rfind("</body>")
    (out / (name + ".html")).write_text(
        html[:idx] + inject + html[idx:], encoding="utf-8"
    )

print("generated", len(views), "views at", out)
