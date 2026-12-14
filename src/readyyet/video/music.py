"""The demo video's background music (RY_35): one royalty-free track, quietly
under the voice.

`music_mix` is pure and tested in tests/test_video_build.py; build.py measures
the loudness with ffmpeg and mixes.
"""

import math
from dataclasses import dataclass
from pathlib import Path

from readyyet.video.files import has_content

# How far the music sits under the voice, in integrated loudness (LUFS).
BELOW_VOICE_DB = 19.0
FADE_IN_SECONDS = 2.0
FADE_OUT_SECONDS = 3.0


@dataclass(frozen=True)
class MusicMix:
    # The volume change applied to the track, in dB.
    gain_db: float
    fade_in_seconds: float
    fade_out_seconds: float
    # When the fade-out starts, in seconds from the start of the video.
    fade_out_start: float
    # How many times the track plays back to back: more than once when it is
    # shorter than the video.
    plays: int


def music_mix(video_seconds: float, track_seconds: float, voice_lufs: float, track_lufs: float) -> MusicMix:
    """How to lay the track under a voice track of `voice_lufs` in a video of
    `video_seconds`."""
    return MusicMix(
        gain_db=voice_lufs - BELOW_VOICE_DB - track_lufs,
        fade_in_seconds=FADE_IN_SECONDS,
        fade_out_seconds=FADE_OUT_SECONDS,
        fade_out_start=video_seconds - FADE_OUT_SECONDS,
        plays=max(1, math.ceil(video_seconds / track_seconds)),
    )


class MusicMissing(Exception):
    pass


def music_track(music_dir: Path) -> Path:
    """The track to play: the one file named `track.<any audio extension>` in
    `music_dir`, so swapping the music means replacing that one file."""
    tracks = sorted(path for path in music_dir.glob("track.*") if has_content(path))
    if not tracks:
        raise MusicMissing(f"no music in {music_dir}: put the track there as track.<ext> (e.g. track.ogg)")
    if len(tracks) > 1:
        names = ", ".join(path.name for path in tracks)
        raise MusicMissing(f"{music_dir} has more than one track ({names}); keep only one")
    return tracks[0]
