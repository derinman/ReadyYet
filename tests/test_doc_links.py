"""The docs seam: every relative link in the README and in the Markdown pages
under docs/ points to a file or folder that exists in the repo, so a reader
who follows one never hits a dead end. The README also links to the live hub,
so a reviewer can get from the repo to the site as well as the other way. Wording and layout are checked in
review, not here."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

LIVE_HUB = "https://readyyet.yiminman.com"

PAGES = [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]

FENCE = re.compile(r"^(```|~~~).*?^\1", re.MULTILINE | re.DOTALL)
INLINE_CODE = re.compile(r"`[^`\n]*`")
LINK = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
AUTOLINK = re.compile(r"<(https?://[^>\s]+)>")
NOT_RELATIVE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|#)", re.IGNORECASE)


def prose(page: Path) -> str:
    """The page's text without code blocks or inline code, where links are not links."""
    return INLINE_CODE.sub("", FENCE.sub("", page.read_text(encoding="utf-8")))


def relative_links(page: Path) -> list[str]:
    text = prose(page)
    return [target for target in LINK.findall(text) if not NOT_RELATIVE.match(target)]


def all_links(page: Path) -> list[str]:
    text = prose(page)
    return LINK.findall(text) + AUTOLINK.findall(text)


def resolve(page: Path, target: str) -> Path:
    path = target.split("#", 1)[0].split("?", 1)[0]
    if path.startswith("/"):
        return ROOT / path.lstrip("/")
    return page.parent / path


@pytest.mark.parametrize("page", PAGES, ids=lambda page: str(page.relative_to(ROOT)))
def test_every_relative_link_points_to_a_file_in_the_repo(page: Path):
    broken = [target for target in relative_links(page) if not resolve(page, target).exists()]

    assert broken == [], f"{page.relative_to(ROOT)} links to missing files: {broken}"


def test_the_readme_links_to_the_live_hub():
    hub_links = [
        target for target in all_links(ROOT / "README.md") if target.rstrip("/") == LIVE_HUB
    ]

    assert hub_links, f"README.md has no link to the live hub {LIVE_HUB}"
