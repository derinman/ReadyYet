"""File checks shared by the stills command and the video build."""

from pathlib import Path


def has_content(path: Path) -> bool:
    """Whether the path is a file with something in it: an empty file counts as missing."""
    return path.is_file() and path.stat().st_size > 0
