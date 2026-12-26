#!/usr/bin/env python3
"""全リポジトリ（非公開含む）の言語を集計し、README の Tech Stack バッジを更新する。"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request

API = "https://api.github.com"
TOKEN = os.environ["PROFILE_TOKEN"]
ROOT = os.path.join(os.path.dirname(__file__), "..")
README = os.path.join(ROOT, "README.md")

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
    totals = {}
    repos = all_repos()
    for repo in repos:
        if repo["fork"] and not INCLUDE_FORKS:
            continue
        langs, _ = get(repo["languages_url"])
        for lang, size in langs.items():
            totals[lang] = totals.get(lang, 0) + size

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
    if new != text:
        open(README, "w", encoding="utf-8").write(new)
    print("languages:", ", ".join(names))


if __name__ == "__main__":
    main()
