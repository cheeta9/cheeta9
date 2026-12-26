#!/usr/bin/env python3
"""全リポジトリ（非公開含む）の言語を集計し、README の Tech Stack バッジを更新する。"""
import hashlib
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from xml.sax.saxutils import escape

API = "https://api.github.com"
TOKEN = os.environ["PROFILE_TOKEN"]
ROOT = os.path.join(os.path.dirname(__file__), "..")
README = os.path.join(ROOT, "README.md")
CARD = os.path.join(ROOT, "assets", "stats.svg")

# ---- 設定 -------------------------------------------------------------
# この言語は集計しても表示しない
EXCLUDE = {"Lua", "Shell", "C", "Makefile", "HTML", "CSS", "SCSS", "Dockerfile", "Vim Script", "Vim script"}
# 集計でこのバイト数に満たない言語は表示しない（少量でも拾いたいので小さめ）
MIN_BYTES = 3000
# 自動検出できないもの（フレームワークなど）は固定で追加
EXTRA = ["Rails", "React"]
# フォークは集計しない
INCLUDE_FORKS = False
# -----------------------------------------------------------------------

# 表示名: (バッジの色, simple-icons のロゴ名)
BADGES = {
    "Ruby": ("CC342D", "ruby"),
    "Rails": ("D30001", "rubyonrails"),
    "TypeScript": ("3178C6", "typescript"),
    "JavaScript": ("F7DF1E", "javascript"),
    "React": ("61DAFB", "react"),
    "Vue": ("4FC08D", "vuedotjs"),
    "Python": ("3776AB", "python"),
    "Go": ("00ADD8", "go"),
    "Rust": ("000000", "rust"),
    "Java": ("007396", "openjdk"),
    "Kotlin": ("7F52FF", "kotlin"),
    "Swift": ("F05138", "swift"),
    "PHP": ("777BB4", "php"),
    "C++": ("00599C", "cplusplus"),
    "C#": ("512BD4", "dotnet"),
    "Dart": ("0175C2", "dart"),
    "Elixir": ("4B275F", "elixir"),
}
# GitHub の言語名 -> 表示名
RENAME = {"Vue": "Vue.js"}


def get(url, body=None):
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode() if body else None,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(req) as res:
        return json.load(res), res.headers


def all_repos():
    repos, page = [], 1
    while True:
        data, _ = get(f"{API}/user/repos?affiliation=owner&visibility=all&per_page=100&page={page}")
        repos += data
        if len(data) < 100:
            return repos
        page += 1


def contributions():
    """直近1年のコントリビューション（非公開込み）。取れなければ None。"""
    q = "{viewer{contributionsCollection{totalCommitContributions restrictedContributionsCount totalPullRequestContributions totalIssueContributions}}}"
    try:
        data, _ = get(f"{API}/graphql", {"query": q})
        c = data["data"]["viewer"]["contributionsCollection"]
        return {
            "commits": c["totalCommitContributions"] + c["restrictedContributionsCount"],
            "prs": c["totalPullRequestContributions"],
            "issues": c["totalIssueContributions"],
        }
    except Exception as e:  # noqa: BLE001
        print("contributions unavailable:", e)
        return None


LANG_COLORS = {
    "Ruby": "#CC342D", "TypeScript": "#3178C6", "JavaScript": "#F1E05A", "Vue": "#41B883",
    "Python": "#3572A5", "Go": "#00ADD8", "Rust": "#DEA584", "Slim": "#2B2B2B", "Lua": "#000080",
    "Shell": "#89E051", "C": "#555555", "HTML": "#E34C26", "CSS": "#563D7C", "Java": "#B07219",
    "Kotlin": "#A97BFF", "Swift": "#F05138", "PHP": "#4F5D95", "Dart": "#00B4AB", "Elixir": "#6E4A7E",
}
FALLBACK = ["#8B949E", "#6E7681", "#A5A5A5", "#57606A"]
CARD_EXCLUDE = EXCLUDE  # カードもバッジと同じ除外リストを使う
CARD_LANGS = 8  # カードに出す言語数


def render_card(stats, totals):
    fg, sub, bg, border = "#E6EDF3", "#8B949E", "#0D1117", "#30363D"
    rows = [
        ("Repositories", stats["repos"]),
        ("Stars", stats["stars"]),
        ("Commits (1y)", stats["commits"]),
        ("Pull requests (1y)", stats["prs"]),
        ("Issues (1y)", stats["issues"]),
    ]
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="210" viewBox="0 0 640 210" role="img" aria-label="GitHub stats">',
        f'<rect x=".5" y=".5" width="639" height="209" rx="8" fill="{bg}" stroke="{border}"/>',
        f'<g font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif" fill="{fg}">',
        '<text x="24" y="34" font-size="16" font-weight="600">GitHub Stats</text>',
        '<text x="340" y="34" font-size="16" font-weight="600">Top Languages</text>',
    ]
    for i, (label, val) in enumerate(rows):
        y = 66 + i * 28
        out.append(f'<text x="24" y="{y}" font-size="13" fill="{sub}">{escape(label)}</text>')
        out.append(f'<text x="290" y="{y}" font-size="13" font-weight="600" text-anchor="end">{escape(str(val))}</text>')

    langs = [(l, b) for l, b in sorted(totals.items(), key=lambda x: -x[1]) if l not in CARD_EXCLUDE][:CARD_LANGS]
    total = sum(b for _, b in langs) or 1
    x, i = 340.0, 0
    segs, legend = [], []
    for n, (lang, size) in enumerate(langs):
        w = 276 * size / total
        color = LANG_COLORS.get(lang, FALLBACK[n % len(FALLBACK)])
        segs.append(f'<rect x="{x:.1f}" y="50" width="{w:.1f}" height="10" fill="{color}"/>')
        x += w
        lx, ly = 340 + (n % 2) * 140, 92 + (n // 2) * 28
        legend.append(f'<circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{color}"/>')
        legend.append(f'<text x="{lx + 16}" y="{ly}" font-size="13">{escape(lang)} <tspan fill="{sub}">{100 * size / total:.1f}%</tspan></text>')
    out.append('<clipPath id="bar"><rect x="340" y="50" width="276" height="10" rx="5"/></clipPath>')
    out.append('<g clip-path="url(#bar)">' + "".join(segs) + "</g>")
    out += legend
    out += ["</g>", "</svg>"]
    os.makedirs(os.path.dirname(CARD), exist_ok=True)
    with open(CARD, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


def badge(name):
    color, logo = BADGES.get(name, ("555555", None))
    label = RENAME.get(name, name)
    q = urllib.parse.quote(label.replace("-", "--"), safe="")
    url = f"https://img.shields.io/badge/-{q}-{color}?style=for-the-badge"
    if logo:
        url += f"&logo={logo}&logoColor=white"
    return f"![{label}]({url})"


def recent_block(repos, limit=5):
    """最近更新した公開リポジトリ（非公開・フォークは除く）。"""
    pub = [r for r in repos if not r["private"] and not r["fork"] and r["name"] != "cheeta9"]
    pub.sort(key=lambda r: r["pushed_at"], reverse=True)
    lines = []
    for r in pub[:limit]:
        desc = f" - {r['description']}" if r.get("description") else ""
        lang = f" `{r['language']}`" if r.get("language") else ""
        lines.append(f"- [{r['name']}]({r['html_url']}){lang}{desc}")
    return "\n".join(lines) or "- (まだありません)"


def replace_block(text, name, body):
    new, n = re.subn(
        rf"(<!--{name}_START-->\n).*?(\n<!--{name}_END-->)",
        lambda m: m.group(1) + body + m.group(2),
        text,
        flags=re.S,
    )
    if n != 1:
        sys.exit(f"README に <!--{name}_START--> / <!--{name}_END--> が見つかりません")
    return new


def main():
    totals, stars, nrepos = {}, 0, 0
    repos = all_repos()
    for repo in repos:
        if repo["fork"] and not INCLUDE_FORKS:
            continue
        nrepos += 1
        stars += repo["stargazers_count"]
        langs, _ = get(repo["languages_url"])
        for lang, size in langs.items():
            totals[lang] = totals.get(lang, 0) + size

    c = contributions() or {"commits": "-", "prs": "-", "issues": "-"}
    render_card({"repos": nrepos, "stars": stars, **c}, totals)

    names = [
        l for l, size in sorted(totals.items(), key=lambda x: -x[1])
        if size >= MIN_BYTES and l not in EXCLUDE
    ]
    for e in EXTRA:
        if e not in names and RENAME.get(e, e) not in names:
            names.append(e)

    block = "\n".join(badge(n) for n in names)
    text = open(README, encoding="utf-8").read()
    new = replace_block(text, "TECH", block)
    new = replace_block(new, "RECENT", recent_block(repos))
    # カードの中身が変わったら画像URLも変えて、GitHub の画像キャッシュを回避する
    digest = hashlib.sha256(open(CARD, "rb").read()).hexdigest()[:8]
    new = re.sub(r"assets/stats\.svg(\?v=\w+)?", f"assets/stats.svg?v={digest}", new)
    if new != text:
        open(README, "w", encoding="utf-8").write(new)
    print("languages:", ", ".join(names))


if __name__ == "__main__":
    main()
