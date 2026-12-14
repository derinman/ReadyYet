"""The stills command's contract with the video build (RY_28): the numbered
still filenames and the check for missing ones. The browser run itself is not
part of pytest; running `uv run --group stills stills` is its own check."""

from pathlib import Path

from readyyet.video.stills import STILLS, missing_stills

EXPECTED = [
    "01-vendor-sign-in.png",
    "02-vendor-qr-code.png",
    "03-board-waiting.png",
    "04-vendor-ready-refused.png",
    "05-vendor-ready-after-claim.png",
    "06-board-ready.png",
    "07-board-collected.png",
]


def test_the_stills_have_stable_numbered_names_in_flow_order():
    assert [still.filename for still in STILLS] == EXPECTED


def test_missing_stills_names_every_still_not_in_the_folder(tmp_path: Path):
    (tmp_path / "01-vendor-sign-in.png").write_bytes(b"png")
    (tmp_path / "06-board-ready.png").write_bytes(b"png")
    (tmp_path / "notes.txt").write_text("not a still")

    assert missing_stills(tmp_path) == [
        "02-vendor-qr-code.png",
        "03-board-waiting.png",
        "04-vendor-ready-refused.png",
        "05-vendor-ready-after-claim.png",
        "07-board-collected.png",
    ]


def test_an_empty_still_file_counts_as_missing(tmp_path: Path):
    for name in EXPECTED:
        (tmp_path / name).write_bytes(b"png")
    (tmp_path / "03-board-waiting.png").write_bytes(b"")

    assert missing_stills(tmp_path) == ["03-board-waiting.png"]


def test_no_stills_are_missing_when_all_are_there(tmp_path: Path):
    for name in EXPECTED:
        (tmp_path / name).write_bytes(b"png")

    assert missing_stills(tmp_path) == []
