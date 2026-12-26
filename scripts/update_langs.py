#!/usr/bin/env python3
"""全リポジトリ（非公開含む）の言語を集計し、Top Languages のカード画像（SVG）を生成する。"""
import hashlib
import json
import os
import re
import urllib.request
from xml.sax.saxutils import escape

API = "https://api.github.com"
TOKEN = os.environ["PROFILE_TOKEN"]
ROOT = os.path.join(os.path.dirname(__file__), "..")
README = os.path.join(ROOT, "README.md")
CARD = os.path.join(ROOT, "assets", "top-langs.svg")

# ---- 設定 -------------------------------------------------------------
# この言語は集計しても表示しない
EXCLUDE = {"Lua", "Shell", "C", "Makefile", "HTML", "CSS", "SCSS", "Dockerfile", "Procfile", "Vim Script", "Vim script"}
# フォークは集計しない
INCLUDE_FORKS = False
# -----------------------------------------------------------------------


def get(url):
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(req) as res:
        return json.load(res)


def all_repos():
    repos, page = [], 1
    while True:
        data = get(f"{API}/user/repos?affiliation=owner&visibility=all&per_page=100&page={page}")
        repos += data
        if len(data) < 100:
            return repos
        page += 1


LANG_COLORS = {
    "Ruby": "#CC342D", "TypeScript": "#3178C6", "JavaScript": "#F1E05A", "Vue": "#41B883",
    "Python": "#3572A5", "Go": "#00ADD8", "Rust": "#DEA584", "Slim": "#2B2B2B", "Lua": "#000080",
    "Shell": "#89E051", "C": "#555555", "HTML": "#E34C26", "CSS": "#563D7C", "Java": "#B07219",
    "Kotlin": "#A97BFF", "Swift": "#F05138", "PHP": "#4F5D95", "Dart": "#00B4AB", "Elixir": "#6E4A7E",
}
FALLBACK = ["#8B949E", "#6E7681", "#A5A5A5", "#57606A"]
CARD_EXCLUDE = EXCLUDE  # カードもバッジと同じ除外リストを使う
CARD_LANGS = 8  # カードに出す言語数


def render_card(totals):
    fg, sub, bg, border = "#E6EDF3", "#8B949E", "#0D1117", "#30363D"
    langs = [(l, b) for l, b in sorted(totals.items(), key=lambda x: -x[1]) if l not in CARD_EXCLUDE][:CARD_LANGS]
    total = sum(b for _, b in langs) or 1
    rows = (len(langs) + 3) // 4
    height = 84 + rows * 28
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="{height}" viewBox="0 0 640 {height}" role="img" aria-label="Top Languages">',
        f'<rect x=".5" y=".5" width="639" height="{height - 1}" rx="8" fill="{bg}" stroke="{border}"/>',
        f'<g font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif" fill="{fg}">',
        '<text x="24" y="34" font-size="16" font-weight="600">Top Languages</text>',
        '<clipPath id="bar"><rect x="24" y="48" width="592" height="10" rx="5"/></clipPath>',
    ]
    x, segs, legend = 24.0, [], []
    for n, (lang, size) in enumerate(langs):
        w = 592 * size / total
        color = LANG_COLORS.get(lang, FALLBACK[n % len(FALLBACK)])
        segs.append(f'<rect x="{x:.1f}" y="48" width="{w:.1f}" height="10" fill="{color}"/>')
        x += w
        lx, ly = 24 + (n % 4) * 148, 90 + (n // 4) * 28
        legend.append(f'<circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{color}"/>')
        legend.append(f'<text x="{lx + 16}" y="{ly}" font-size="13">{escape(lang)} <tspan fill="{sub}">{100 * size / total:.1f}%</tspan></text>')
    out.append('<g clip-path="url(#bar)">' + "".join(segs) + "</g>")
    out += legend
    out += ["</g>", "</svg>"]
    os.makedirs(os.path.dirname(CARD), exist_ok=True)
    with open(CARD, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


def main():
    totals = {}
    for repo in all_repos():
        if repo["fork"] and not INCLUDE_FORKS:
            continue
        for lang, size in get(repo["languages_url"]).items():
            totals[lang] = totals.get(lang, 0) + size

    render_card(totals)

    # カードの中身が変わったら画像URLも変えて、GitHub の画像キャッシュを回避する
    digest = hashlib.sha256(open(CARD, "rb").read()).hexdigest()[:8]
    text = open(README, encoding="utf-8").read()
    new = re.sub(r"assets/top-langs\.svg(\?v=\w+)?", f"assets/top-langs.svg?v={digest}", text)
    if new != text:
        open(README, "w", encoding="utf-8").write(new)
    print("languages:", ", ".join(l for l, _ in sorted(totals.items(), key=lambda x: -x[1]) if l not in EXCLUDE))


if __name__ == "__main__":
    main()
