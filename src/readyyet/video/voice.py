"""The demo video's voice (RY_32): each narration line read aloud by edge-tts.

The spoken text is exactly the subtitle line. Each line's audio is cached in
VOICE_CACHE (gitignored), keyed by the text, the voice and the speed, so a
rebuild with unchanged text needs no network. `uv run --group stills
voice-samples` saves a 10-second sample of each candidate voice for the author.

`voice_cache_key` is pure and tested in tests/test_video_build.py; the rest
calls edge-tts (needs network) and ffprobe/ffmpeg.
"""

import asyncio
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

from readyyet.config import REPO_ROOT

# 曉臻, Taiwanese Mandarin. Change VOICE (or RATE) and rebuild; the cache keeps
# both versions apart, so only the changed voice is fetched.
VOICE = "zh-TW-HsiaoChenNeural"
# The speaking speed, as edge-tts takes it: "+10%" is 10% faster than normal.
RATE = "+13%"
VOICE_CACHE = REPO_ROOT / "video" / "voice-cache"

# The candidates the author picks from by ear: 曉臻, 曉雨, 雲哲.
SAMPLE_VOICES = {
    "曉臻": "zh-TW-HsiaoChenNeural",
    "曉雨": "zh-TW-HsiaoYuNeural",
    "雲哲": "zh-TW-YunJheNeural",
}
SAMPLE_SECONDS = 10
SAMPLES_DIR = REPO_ROOT / "video" / "voice-samples"


class VoiceFailed(Exception):
    pass


def voice_cache_key(text: str, voice: str, rate: str) -> str:
    """The cache file name (without extension) for one line in one voice at one speed."""
    return hashlib.sha256(f"{voice}\n{rate}\n{text}".encode("utf-8")).hexdigest()[:32]


def line_audio(text: str, voice: str = VOICE, rate: str = RATE, cache: Path = VOICE_CACHE) -> Path:
    """The mp3 of `text` read aloud: from the cache, or synthesized with edge-tts
    and cached. Raises VoiceFailed naming the line if synthesis fails."""
    path = cache / f"{voice_cache_key(text, voice, rate)}.mp3"
    if path.is_file() and path.stat().st_size > 0:
        return path
    cache.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".part")
    try:
        import edge_tts

        asyncio.run(edge_tts.Communicate(text, voice, rate=rate).save(str(partial)))
    except Exception as error:  # edge-tts raises several kinds; all mean no audio.
        partial.unlink(missing_ok=True)
        raise VoiceFailed(f"could not synthesize the line 「{text}」 with {voice} at {rate}: {error!r}") from None
    if not partial.is_file() or partial.stat().st_size == 0:
        partial.unlink(missing_ok=True)
        raise VoiceFailed(f"edge-tts returned no audio for the line 「{text}」 with {voice} at {rate}")
    partial.replace(path)
    return path


def audio_seconds(path: Path) -> float:
    """The length of an audio file, from ffprobe."""
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True,
    )  # fmt: skip
    try:
        return float(result.stdout.strip())
    except ValueError:
        raise VoiceFailed(f"ffprobe could not read {path}:\n{result.stderr[-2000:]}") from None


def samples_main() -> None:
    """Save SAMPLE_SECONDS of the same narration in each candidate voice to SAMPLES_DIR."""
    from readyyet.video.build import NARRATION_DIR, SCENES, narration_lines

    if not shutil.which("ffmpeg"):
        print("FAILED: `ffmpeg` is not on PATH", file=sys.stderr)
        raise SystemExit(1)
    first = NARRATION_DIR / SCENES[0].narration
    text = "".join(narration_lines(first.read_text(encoding="utf-8"))[:3])
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    for name, voice in SAMPLE_VOICES.items():
        try:
            source = line_audio(text, voice)
        except VoiceFailed as failure:
            print(f"FAILED: {failure}", file=sys.stderr)
            raise SystemExit(1) from None
        target = SAMPLES_DIR / f"{name}-{voice}.mp3"
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(source),
             "-t", str(SAMPLE_SECONDS), "-c:a", "libmp3lame", "-q:a", "2", str(target)],
            check=True,
        )  # fmt: skip
        print(f"{target}: {audio_seconds(target):.1f} s")
    print(f"\nAll {len(SAMPLE_VOICES)} samples read: {text}")
