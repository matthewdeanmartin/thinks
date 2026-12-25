"""
Turn one's own thinks files into HTML, plain text and Atom for a static site.

Usage: python src/thinks/generate_own_feed.py [output folder, default _site]

A think is a top-level "- " list item in thinks/YYYY-MM-thinks.md, newest first. It runs until the next one.
It may hold an image and a "[Post comment](commit url)" link. The commit supplies the date.
"""

from __future__ import annotations

import html
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = "https://matthewdeanmartin.github.io/thinks/"
AUTHOR = "Matthew Martin"

COMMENT = re.compile(r"(?:- )?\[Post comment\]\((https://github\.com/[^)\s]+/commit/([0-9a-f]{7,40}))\)")
MD_IMAGE = re.compile(r"!\[([^\]]*)\]\((https?://[^)\s]+)\)\.?")
HTML_IMAGE = re.compile(r"<img\b[^>]*>", re.S)


@dataclass
class Think:
    """One short post."""

    text: str
    month: str
    comment_url: str = ""
    commit: str = ""
    image_url: str = ""
    image_alt: str = ""
    date: datetime | None = None


def parse(markdown: str, month: str) -> list[Think]:
    """Split a thinks file into thinks."""
    thinks = []
    for block in re.split(r"(?m)^- ", markdown)[1:]:
        think = Think(text="", month=month)
        if match := COMMENT.search(block):
            think.comment_url, think.commit = match.groups()
            block = COMMENT.sub("", block)
        if match := MD_IMAGE.search(block):
            think.image_alt, think.image_url = match.groups()
            block = MD_IMAGE.sub("", block)
        elif match := HTML_IMAGE.search(block):
            attributes = dict(re.findall(r'(\w+)="([^"]*)"', match[0]))
            if attributes.get("src", "").startswith("https://"):
                think.image_url = html.unescape(attributes["src"])
                think.image_alt = html.unescape(attributes.get("alt", ""))
            block = HTML_IMAGE.sub("", block)
        think.text = " ".join(block.split())
        if think.text or think.image_url:
            thinks.append(think)
    return thinks


def commit_date(commit: str) -> datetime | None:
    """Look up when a commit was made. None if this checkout doesn't have it."""
    if not commit:
        return None
    result = subprocess.run(
        ["git", "log", "-1", "--format=%aI", commit, "--"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    return datetime.fromisoformat(result.stdout.strip()) if result.returncode == 0 and result.stdout.strip() else None


def load(folder: Path) -> list[Think]:
    """Read every month, newest first."""
    thinks = []
    for path in sorted(folder.glob("*-thinks.md"), reverse=True):
        thinks += parse(path.read_text(encoding="utf-8"), path.name.removesuffix("-thinks.md"))
    for think in thinks:
        think.date = commit_date(think.commit)
    return thinks


def inline(text: str) -> str:
    """Escape text, then allow `code` and links."""
    text = html.escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    return re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', text)


def when(think: Think) -> str:
    """Human date, or the month if the commit is unknown."""
    if think.date:
        return f"{think.date:%B} {think.date.day}, {think.date.year}"
    return f"{datetime.strptime(think.month, '%Y-%m'):%B %Y}"


def to_html(thinks: list[Think]) -> str:
    """Render the list items of the feed."""
    items = []
    for think in thinks:
        stamp = think.date.isoformat() if think.date else think.month
        image = (
            f'<img src="{html.escape(think.image_url)}" alt="{html.escape(think.image_alt)}">'
            if think.image_url
            else ""
        )
        reply = (
            f' <a href="{html.escape(think.comment_url)}">Reply on commit <code>{think.commit[:7]}</code></a>'
            if think.comment_url
            else ""
        )
        items.append(
            f'<li><article><p>{inline(think.text)}</p>{image}'
            f'<footer><time datetime="{stamp}">{when(think)}</time>{reply}</footer></article></li>'
        )
    return "\n".join(items)


def to_text(thinks: list[Think]) -> str:
    """Render plain text."""
    blocks = []
    for think in thinks:
        lines = [when(think), think.text]
        if think.image_url:
            lines.append(f"{think.image_alt}: {think.image_url}")
        if think.comment_url:
            lines.append(f"Comment: {think.comment_url}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n"


def to_atom(thinks: list[Think]) -> str:
    """Render an Atom feed. Only thinks with a commit have the stable id and date Atom needs."""
    dated = [think for think in thinks if think.date]
    updated = max((think.date for think in dated), default=datetime(2022, 10, 1, tzinfo=timezone.utc))
    entries = "".join(
        f"""  <entry>
    <title>{html.escape(think.text[:80])}</title>
    <id>{html.escape(think.comment_url)}</id>
    <link href="{html.escape(think.comment_url)}"/>
    <updated>{think.date.isoformat()}</updated>
    <content>{html.escape(think.text)}</content>
  </entry>
"""
        for think in dated
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>{AUTHOR} thinks</title>
  <id>{SITE}</id>
  <link href="{SITE}"/>
  <link rel="self" href="{SITE}feed.xml"/>
  <author><name>{AUTHOR}</name></author>
  <updated>{updated.isoformat()}</updated>
{entries}</feed>
"""


def build(output: Path) -> int:
    """Write the site and return how many thinks it holds."""
    thinks = load(ROOT / "thinks")
    if not thinks:
        raise SystemExit("No thinks found; not building an empty site.")
    shutil.copytree(ROOT / "thinks_reader", output, dirs_exist_ok=True)
    page = output / "index.html"
    template = page.read_text(encoding="utf-8")
    if "<!-- thinks -->" not in template:
        raise SystemExit("thinks_reader/index.html has lost its <!-- thinks --> marker.")
    page.write_text(template.replace("<!-- thinks -->", to_html(thinks)), encoding="utf-8", newline="\n")
    (output / "plain_text.txt").write_text(to_text(thinks), encoding="utf-8", newline="\n")
    (output / "feed.xml").write_text(to_atom(thinks), encoding="utf-8", newline="\n")
    return len(thinks)


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "_site")
    print(f"Built {build(target)} thinks into {target}")
