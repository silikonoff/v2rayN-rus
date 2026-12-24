#!/usr/bin/env python3
"""Refresh the README's official prerelease links using GitHub CLI."""

import json
import re
import subprocess
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
RELEASES = "https://github.com/2dust/v2rayN/releases"
DEB = "v2rayN-linux-64.deb"
RELEASE_QUERY = (
    '.[] | select(.prerelease and (.draft|not) and .published_at) '
    '| {tag_name, published_at, assets: [.assets[].name]}'
)


def fetch_preview():
    result = subprocess.run(
        ["gh", "api", "--paginate", "repos/2dust/v2rayN/releases?per_page=100",
         "--jq", RELEASE_QUERY],
        capture_output=True, text=True, encoding="utf-8", check=True, timeout=120,
    )
    return select_preview(result.stdout)


def select_preview(output):
    releases = [json.loads(line) for line in output.splitlines() if line.strip()]
    return max(releases, key=lambda release: release["published_at"], default=None)


def replace_region(text, name, body):
    start = f"<!-- preview-{name}:start -->"
    end = f"<!-- preview-{name}:end -->"
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) >= text.index(end):
        raise ValueError(f"README preview region '{name}' is missing or ambiguous")
    return text[:text.index(start) + len(start)] + "\n\n" + body + "\n\n" + text[text.index(end):]


def render_readme(text, release):
    stable_button = (
        "[![Скачать стабильную версию]"
        "(https://img.shields.io/badge/СКАЧАТЬ-СТАБИЛЬНАЯ_ВЕРСИЯ-2563eb?style=for-the-badge)]"
        f"({RELEASES}/latest)"
    )
    table = (
        "| Канал | Для чего выбрать | Загрузка |\n"
        "|---|---|---|\n"
        f"| **Стабильный** | Повседневное использование | [Последний стабильный релиз]({RELEASES}/latest) |"
    )
    if release is None:
        preview_button = ""
        row = "| **Preview** | Предварительных выпусков нет | — |"
    else:
        tag = release["tag_name"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", tag):
            raise ValueError("Unexpected upstream release tag")
        encoded = quote(tag, safe="")
        badge = quote(tag.replace("-", "--").replace("_", "__"), safe="")
        url = f"{RELEASES}/tag/{encoded}"
        preview_button = (
            f"\n[![Скачать предварительную версию {tag}]"
            f"(https://img.shields.io/badge/СКАЧАТЬ-{badge}_PREVIEW-d97706?style=for-the-badge)]({url})"
        )
        links = f"[Все пакеты {tag}]({url})"
        if DEB in release["assets"]:
            links += f" · [Linux x64 DEB]({RELEASES}/download/{encoded}/{DEB})"
        row = f"| **{tag} Preview** | Проверка новых функций | {links} |"
    text = replace_region(text, "buttons", stable_button + preview_button)
    return replace_region(text, "downloads", table + "\n" + row)


def main():
    readme = ROOT / "README.md"
    before = readme.read_text(encoding="utf-8")
    release = fetch_preview()
    after = render_readme(before, release)
    if before != after:
        readme.write_text(after, encoding="utf-8", newline="\n")
        print("Updated official Preview links in README")
    else:
        print("Official Preview links are already current")
    print(f"Published prerelease: {release['tag_name'] if release else 'none'}")


if __name__ == "__main__":
    main()
