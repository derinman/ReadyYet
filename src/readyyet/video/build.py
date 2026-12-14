"""`uv run --group stills video`: build the demo video (RY_28, voiced in RY_32).

From the stills (`uv run --group stills stills`), the shared SVG diagrams and
one narration file per scene, it renders a 1920×1080 frame for each shot in
Chromium, has edge-tts read each narration line aloud (see voice.py; cached),
times every scene by its voice, lays the background music from video/music/
quietly under it (see music.py; RY_35), burns the narration in as Traditional
Chinese subtitles with ffmpeg, and writes an H.264 mp4 with one AAC track. It
then checks the result (size, length, one audio track) and copies it into the
front end's static files, so `npm run build` and the deploy include it. Both
copies are gitignored.

The top half of this file is pure (scenes, timing, checks) and tested in
tests/test_video_build.py; the bottom half drives Chromium and ffmpeg.
"""

import html
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from readyyet.config import REPO_ROOT
from readyyet.video.files import has_content
from readyyet.video.music import MusicMissing, music_mix, music_track
from readyyet.video.voice import (
    RATE,
    SAMPLE_SECONDS,
    SAMPLE_VOICES,
    SAMPLES_DIR,
    VOICE,
    VoiceFailed,
    audio_seconds,
    line_audio,
)

class BuildFailed(Exception):
    pass


CHARACTERS_PER_SECOND = 5
EXTRA_SECONDS = 1.5
# The silence after each spoken line.
PAUSE_SECONDS = 0.3


def scene_seconds(narration: str, override: float | None = None) -> float:
    """How long a scene stays on screen: `override` if given (a narration
    file's `# 秒數: N` header), otherwise 1 s per 5 characters of subtitle (spaces and line breaks are not
    read) plus 1.5 s."""
    if override is not None:
        return float(override)
    characters = sum(1 for c in narration if not c.isspace())
    return characters / CHARACTERS_PER_SECOND + EXTRA_SECONDS


@dataclass(frozen=True)
class Shot:
    """One picture on screen: a phone still, a shared diagram, or a title card.
    Exactly one of still, diagram and card is set."""

    still: str | None = None
    diagram: str | None = None
    card: str | None = None
    # A short label beside a phone still, e.g. whose phone it is.
    caption: str = ""


@dataclass(frozen=True)
class Scene:
    """One part of the video. Its subtitles come from its narration file, one
    cue per non-empty line; its shots share the cues in order. The file can set
    the scene's duration with a `# 秒數: N` line."""

    narration: str
    shots: tuple[Shot, ...]


VENDOR = "攤商的手機"
CUSTOMER = "顧客的手機"

SCENES: tuple[Scene, ...] = (
    Scene("01-problem.txt", (Shot(card="餐好了沒？\n只能走回攤位問"),)),
    Scene("02-flow-diagram.txt", (Shot(diagram="core-flow.svg"),)),
    Scene(
        "03-happy-path.txt",
        (
            Shot(still="01-vendor-sign-in.png", caption=VENDOR),
            Shot(still="02-vendor-qr-code.png", caption=VENDOR),
            Shot(still="03-board-waiting.png", caption=CUSTOMER),
            Shot(still="06-board-ready.png", caption=CUSTOMER),
            Shot(still="07-board-collected.png", caption=CUSTOMER),
        ),
    ),
    Scene(
        "04-error-path.txt",
        (
            Shot(still="04-vendor-ready-refused.png", caption=VENDOR),
            Shot(still="05-vendor-ready-after-claim.png", caption=VENDOR),
        ),
    ),
    Scene(
        "05-design-choice.txt",
        (
            Shot(still="03-board-waiting.png", caption="顧客不用 App、不用帳號"),
            Shot(card="每一條規則\n都由伺服器把關"),
        ),
    ),
    Scene("06-security-diagram.txt", (Shot(diagram="security.svg"),)),
    Scene("07-next-steps.txt", (Shot(card="還沒解決的事\n與下一步"),)),
)


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class TimedShot:
    shot: Shot
    start: float
    end: float


@dataclass(frozen=True)
class Timeline:
    cues: tuple[Cue, ...]
    shots: tuple[TimedShot, ...]
    seconds: float


def narration_lines(text: str) -> list[str]:
    """The subtitle cues in a narration file: its non-empty lines, except
    lines starting with `#`, which are notes to the author."""
    lines = (line.strip() for line in text.splitlines())
    return [line for line in lines if line and not line.startswith("#")]


# `# 秒數: 12` or `# 秒數：7.5`: the scene's seconds on screen, instead of the
# time it takes to read its subtitles. Like every `#` line, never shown.
_DURATION_HEADER = re.compile(r"#\s*秒數\s*[:：]\s*(\d+(?:\.\d+)?)\s*")
_DURATION_HEADER_START = re.compile(r"#\s*秒數")


def narration_seconds(text: str) -> float | None:
    """The duration a narration file sets with its `# 秒數: N` line, or None."""
    for line in text.splitlines():
        found = _DURATION_HEADER.fullmatch(line.strip())
        if found:
            return float(found.group(1))
    return None


def _bad_duration_header(text: str) -> bool:
    return any(
        _DURATION_HEADER_START.match(line.strip()) and not _DURATION_HEADER.fullmatch(line.strip())
        for line in text.splitlines()
    )


def plan(
    narration_dir: Path, scenes: tuple[Scene, ...] = SCENES, voice: Mapping[str, float] | None = None
) -> Timeline:
    """When each subtitle cue and each shot starts and ends.

    `voice` holds each line's audio length in seconds, by its text. In a scene
    whose lines are all in it, a cue lasts its audio plus PAUSE_SECONDS. A scene
    with none of its lines in it (or every scene, without `voice`) lasts as long
    as `scene_seconds` says, and its cues share that in proportion to their
    length. A scene with only some of its lines voiced stops the build. Either
    way a scene's shots take its cues in order, as evenly as they divide."""
    voice = voice or {}
    cues: list[Cue] = []
    shots: list[TimedShot] = []
    clock = 0.0
    for scene in scenes:
        text = (narration_dir / scene.narration).read_text(encoding="utf-8")
        lines = narration_lines(text)
        unvoiced = [line for line in lines if line not in voice]
        if unvoiced and len(unvoiced) < len(lines):
            raise BuildFailed(
                f"narration {narration_dir / scene.narration} has no voice for the line 「{unvoiced[0]}」"
            )
        if unvoiced:
            weights = [float(len("".join(line.split()))) for line in lines]
            total = scene_seconds("".join(lines), narration_seconds(text))
        else:
            weights = [voice[line] + PAUSE_SECONDS for line in lines]
            total = sum(weights)
            override = narration_seconds(text)
            if override is not None:
                if override < total:
                    raise BuildFailed(
                        f"narration {narration_dir / scene.narration} sets `# 秒數: {override:g}`, but its "
                        f"voice needs {total:.1f} s; raise the 秒數 or remove the line"
                    )
                total = override
        scene_cues = []
        start = clock
        for line, weight in zip(lines, weights):
            end = start + total * weight / sum(weights)
            scene_cues.append(Cue(start, end, line))
            start = end
        for i, shot in enumerate(scene.shots):
            shot_cues = [c for n, c in enumerate(scene_cues) if n * len(scene.shots) // len(scene_cues) == i]
            shots.append(TimedShot(shot, shot_cues[0].start, shot_cues[-1].end))
        cues += scene_cues
        clock += total
    return Timeline(tuple(cues), tuple(shots), clock)


def _shot_file(shot: Shot, stills_dir: Path, diagrams_dir: Path) -> tuple[Path, str] | None:
    """The file a shot shows and the message if it is missing; None for a title card."""
    if shot.still:
        hint = "; run `uv run --group stills stills` first"
        return stills_dir / shot.still, f"still {shot.still} is missing from {stills_dir}{hint}"
    if shot.diagram:
        return diagrams_dir / shot.diagram, f"diagram {shot.diagram} is missing from {diagrams_dir}"
    return None


def input_problems(
    stills_dir: Path, diagrams_dir: Path, narration_dir: Path, scenes: tuple[Scene, ...] = SCENES
) -> list[str]:
    """Everything missing before a build can start, one message each, or empty."""
    found: list[str] = []
    seen: set[Path] = set()
    for scene in scenes:
        for shot in scene.shots:
            file = _shot_file(shot, stills_dir, diagrams_dir)
            if file and file[0] not in seen:
                seen.add(file[0])
                if not has_content(file[0]):
                    found.append(file[1])
        path = narration_dir / scene.narration
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        lines = narration_lines(text)
        if _bad_duration_header(text):
            found.append(f"narration {path} has a 秒數 line without a number; write e.g. `# 秒數: 12`")
        if not lines:
            found.append(f"narration {path} is missing or has no subtitle lines")
        elif len(lines) < len(scene.shots):
            found.append(
                f"narration {path} has {len(lines)} subtitle line(s) but the scene has "
                f"{len(scene.shots)} shots; it needs at least one line per shot"
            )
    return found


MAX_BYTES = 25 * 1024 * 1024  # the Workers static asset limit
MIN_SECONDS = 3 * 60
MAX_SECONDS = 5 * 60


def output_problems(size_bytes: int, seconds: float, audio_tracks: int) -> list[str]:
    """What is wrong with a built video, one message each, or empty."""
    found: list[str] = []
    if size_bytes > MAX_BYTES:
        found.append(
            f"the video is {size_bytes / 1024 / 1024:.1f} MiB, over the 25 MiB Workers static asset limit"
        )
    if seconds < MIN_SECONDS:
        found.append(f"the video is {seconds:.1f} s long, shorter than 3 minutes; add narration")
    if seconds > MAX_SECONDS:
        found.append(f"the video is {seconds:.1f} s long, longer than 5 minutes; shorten the narration")
    if audio_tracks == 0:
        found.append("the video has no audio track, but it must carry the voice")
    elif audio_tracks > 1:
        found.append(f"the video has {audio_tracks} audio tracks, but it must have exactly one")
    return found


# Either Traditional Chinese Noto family works; the first one installed is used.
FONTS = ("Noto Sans CJK TC", "Noto Sans TC")


def choose_font(fc_list_families: str) -> str | None:
    """The first of FONTS that `fc-list : family` lists, or None."""
    installed = {name.strip() for line in fc_list_families.splitlines() for name in line.split(",")}
    return next((font for font in FONTS if font in installed), None)


# --- Rendering: Chromium for the frames, ffmpeg for the video. ---------------

STILLS_DIR = REPO_ROOT / "stills"
DIAGRAMS_DIR = REPO_ROOT / "frontend" / "public" / "diagrams"
NARRATION_DIR = REPO_ROOT / "video" / "narration"
# The background music: the one track.<ext> here, with its source and license in SOURCE.md.
MUSIC_DIR = REPO_ROOT / "video" / "music"
OUTPUT = REPO_ROOT / "video" / "build" / "readyyet-demo.mp4"
# Served at /video/readyyet-demo.mp4 by the front end's build.
PUBLIC_COPY = REPO_ROOT / "frontend" / "public" / "video" / "readyyet-demo.mp4"
LOGO = REPO_ROOT / "frontend" / "public" / "logo.svg"

WIDTH, HEIGHT = 1920, 1080
FPS = 30
# Subtitle lines longer than this are split in two near the middle.
SUBTITLE_LINE_CHARACTERS = 28


def main() -> None:
    stills_dir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else STILLS_DIR
    try:
        _build(stills_dir)
    except BuildFailed as failure:
        print(f"\nFAILED: {failure}", file=sys.stderr)
        raise SystemExit(1) from None


def _build(stills_dir: Path) -> None:
    for tool in ("ffmpeg", "ffprobe", "fc-list"):
        if not shutil.which(tool):
            raise BuildFailed(f"`{tool}` is not on PATH; install ffmpeg and fontconfig")
    families = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True).stdout
    font = choose_font(families)
    if font is None:
        raise BuildFailed(
            f"neither {' nor '.join(FONTS)} is installed (e.g. `apt install fonts-noto-cjk`)"
        )
    problems = input_problems(stills_dir, DIAGRAMS_DIR, NARRATION_DIR)
    try:
        track = music_track(MUSIC_DIR)
    except MusicMissing as missing:
        problems.append(str(missing))
    if problems:
        raise BuildFailed("inputs are missing:\n  " + "\n  ".join(problems))

    print(f"Reading the narration aloud ({VOICE}, {RATE}; cached lines need no network)…")
    voice_files = _voice_files(NARRATION_DIR)
    voice = {text: audio_seconds(path) for text, path in voice_files.items()}
    timeline = plan(NARRATION_DIR, voice=voice)
    print(f"{len(SCENES)} scenes, {len(timeline.cues)} subtitles, {timeline.seconds:.1f} s, font {font}")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="readyyet-video-") as tmp:
        work = Path(tmp)
        print("Rendering the frames in Chromium…")
        frames = _render_frames(timeline, stills_dir, work, font)
        (work / "subtitles.ass").write_text(_ass(timeline, font), encoding="utf-8")
        _write_concat_list(timeline, frames, work / "frames.txt")
        print("Assembling the voice track…")
        _voice_track(timeline, voice_files, work)
        print(f"Laying the music ({track.relative_to(REPO_ROOT)}) under the voice…")
        _mix_music(track, timeline.seconds, work)
        print("Encoding with ffmpeg…")
        _encode(work, timeline.seconds)

    size = OUTPUT.stat().st_size
    seconds, audio_tracks = _probe(OUTPUT)
    problems = output_problems(size, seconds, audio_tracks)
    if problems:
        raise BuildFailed(f"{OUTPUT} is not usable:\n  " + "\n  ".join(problems))
    PUBLIC_COPY.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(OUTPUT, PUBLIC_COPY)
    print(f"\nBuilt {OUTPUT}: {seconds:.1f} s, {size / 1024 / 1024:.1f} MiB, voice {VOICE} at {RATE}, music {track.name}")
    print(f"Copied to {PUBLIC_COPY}")


def samples_main() -> None:
    """`uv run --group stills voice-samples`: save SAMPLE_SECONDS of the first
    narration lines in each candidate voice to SAMPLES_DIR, for the author to
    pick from by ear."""
    if not shutil.which("ffmpeg"):
        print("FAILED: `ffmpeg` is not on PATH", file=sys.stderr)
        raise SystemExit(1)
    first = NARRATION_DIR / SCENES[0].narration
    text = "".join(narration_lines(first.read_text(encoding="utf-8"))[:3])
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    try:
        for name, voice in SAMPLE_VOICES.items():
            target = SAMPLES_DIR / f"{name}-{voice}.mp3"
            _run(
                ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(line_audio(text, voice)),
                 "-t", str(SAMPLE_SECONDS), "-c:a", "libmp3lame", "-q:a", "2", str(target)],
                f"ffmpeg could not cut the {name} sample",
            )  # fmt: skip
            print(f"{target}: {audio_seconds(target):.1f} s")
    except (VoiceFailed, BuildFailed) as failure:
        print(f"FAILED: {failure}", file=sys.stderr)
        raise SystemExit(1) from None
    print(f"\nAll {len(SAMPLE_VOICES)} samples read: {text}")


def _voice_files(narration_dir: Path) -> dict[str, Path]:
    """Every narration line's audio, by its text. Stops at the first line that
    cannot be synthesized; never falls back to silence."""
    files: dict[str, Path] = {}
    for scene in SCENES:
        path = narration_dir / scene.narration
        for line in narration_lines(path.read_text(encoding="utf-8")):
            if line not in files:
                try:
                    files[line] = line_audio(line)
                except VoiceFailed as failure:
                    raise BuildFailed(f"{failure}\n  (in {path})") from None
    return files


AUDIO_RATE = 48000


def _run(command: list[str], failure: str, cwd: Path | None = None) -> str:
    """Run ffmpeg or ffprobe and return its stdout and stderr; if it fails,
    stop the build with `failure` and the end of its error output."""
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        raise BuildFailed(f"{failure}:\n{result.stderr[-2000:]}")
    return result.stdout + result.stderr


def _voice_track(timeline: Timeline, voice_files: dict[str, Path], work: Path) -> None:
    """voice.wav: each cue's line, starting with its cue and padded with silence
    to the cue's end, so the voice and the subtitles stay together."""
    segments = ["ffconcat version 1.0"]
    for n, cue in enumerate(timeline.cues, start=1):
        segment = work / f"voice-{n:03d}.wav"
        length = cue.end - cue.start
        command = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(voice_files[cue.text]),
            "-af", f"apad=whole_dur={length:.4f},atrim=end={length:.4f}",
            "-ar", str(AUDIO_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(segment),
        ]  # fmt: skip
        _run(command, f"ffmpeg could not prepare the line 「{cue.text}」")
        segments.append(f"file '{segment}'")
    (work / "voice.txt").write_text("\n".join(segments) + "\n", encoding="utf-8")
    _run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", "voice.txt", "-c:a", "pcm_s16le", "voice.wav"],
        "ffmpeg could not join the voice track", cwd=work,
    )  # fmt: skip


def _loudness(audio: Path) -> float:
    """The integrated loudness of an audio file in LUFS, from ffmpeg's ebur128 filter."""
    failure = f"ffmpeg could not measure the loudness of {audio}"
    output = _run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(audio), "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
        failure,
    )  # fmt: skip
    found = re.findall(r"^\s*I:\s*(-?\d+(?:\.\d+)?) LUFS", output, re.MULTILINE)
    if not found:
        raise BuildFailed(f"{failure}:\n{output[-2000:]}")
    return float(found[-1])


def _mix_music(track: Path, seconds: float, work: Path) -> None:
    """audio.wav: voice.wav with the track under it, BELOW_VOICE_DB quieter than
    the voice, faded in and out, looped if it is shorter than the video."""
    voice_lufs, track_lufs = _loudness(work / "voice.wav"), _loudness(track)
    mix = music_mix(seconds, audio_seconds(track), voice_lufs, track_lufs)
    print(
        f"  voice {voice_lufs:.1f} LUFS, track {track_lufs:.1f} LUFS → {mix.gain_db:+.1f} dB, "
        f"played {mix.plays}×"
    )
    stereo = f"aformat=sample_rates={AUDIO_RATE}:channel_layouts=stereo"
    music = (
        f"[1:a]{stereo},atrim=end={seconds:.4f},volume={mix.gain_db:.2f}dB,"
        f"afade=t=in:d={mix.fade_in_seconds:g},"
        f"afade=t=out:st={mix.fade_out_start:.4f}:d={mix.fade_out_seconds:g}[music]"
    )
    command = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", "voice.wav", "-stream_loop", str(mix.plays - 1), "-i", str(track),
        "-filter_complex", f"[0:a]{stereo}[voice];{music};[voice][music]amix=inputs=2:duration=first:normalize=0",
        "-c:a", "pcm_s16le", "audio.wav",
    ]  # fmt: skip
    _run(command, "ffmpeg could not mix the music under the voice", cwd=work)


def _render_frames(timeline: Timeline, stills_dir: Path, work: Path, font: str) -> list[Path]:
    """One 1920×1080 PNG per shot, in timeline order."""
    from playwright.sync_api import sync_playwright

    frames: list[Path] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        for n, timed in enumerate(timeline.shots, start=1):
            frame = work / f"frame-{n:02d}.png"
            (work / "frame.html").write_text(_frame_html(timed.shot, stills_dir, font), encoding="utf-8")
            page.goto((work / "frame.html").as_uri())
            page.wait_for_load_state("load")
            page.evaluate("document.fonts.ready")
            page.screenshot(path=frame)
            frames.append(frame)
        browser.close()
    return frames


_FRAME_CSS = """
* {{ margin: 0; box-sizing: border-box; }}
html, body {{ width: {width}px; height: {height}px; background: #0a0a0a; color: #f5f5f5;
  font-family: "{font}", sans-serif; overflow: hidden; }}
.mark {{ position: absolute; top: 40px; left: 56px; display: flex; align-items: center; gap: 14px;
  font-size: 36px; font-weight: 700; }}
.mark img {{ width: 48px; height: 48px; }}
/* The picture sits above the subtitle band at the bottom of the frame. */
.stage {{ position: absolute; top: 24px; left: 0; right: 0; height: 840px;
  display: flex; align-items: center; justify-content: center; }}
.phone {{ height: 840px; border-radius: 36px; border: 3px solid #404040; }}
.caption {{ position: absolute; right: calc(50% + 260px); top: 50%; transform: translateY(-50%);
  font-size: 48px; font-weight: 700; color: #fbbf24; text-align: right; max-width: 600px; }}
.diagram {{ height: 840px; width: auto; border-radius: 16px; }}
.card {{ font-size: 96px; font-weight: 700; line-height: 1.35; text-align: center; white-space: pre-line; }}
"""


def _frame_html(shot: Shot, stills_dir: Path, font: str) -> str:
    def uri(path: Path) -> str:
        return html.escape(path.resolve().as_uri())

    mark = f'<div class="mark"><img src="{uri(LOGO)}" alt="">好了沒</div>'
    if shot.still:
        caption = f'<div class="caption">{html.escape(shot.caption)}</div>' if shot.caption else ""
        body = f'{mark}<div class="stage"><img class="phone" src="{uri(stills_dir / shot.still)}"></div>{caption}'
    elif shot.diagram:
        body = f'<div class="stage"><img class="diagram" src="{uri(DIAGRAMS_DIR / shot.diagram)}"></div>'
    else:
        body = f'{mark}<div class="stage"><div class="card">{html.escape(shot.card or "")}</div></div>'
    css = _FRAME_CSS.format(width=WIDTH, height=HEIGHT, font=font)
    return f'<!DOCTYPE html><html lang="zh-Hant-TW"><meta charset="utf-8"><style>{css}</style><body>{body}</body></html>'


_BREAK_AFTER = "，、。：；？！」"
# A line never starts with these.
_NO_LINE_START = "，、。：；？！」）』"


def _wrap(text: str) -> str:
    """Split a long subtitle into two lines near the middle: after punctuation
    if there is some close to the middle, never before closing punctuation, and
    never inside a run of Latin letters or digits."""
    if len(text) <= SUBTITLE_LINE_CHARACTERS:
        return text
    middle = len(text) // 2

    def allowed(i: int) -> bool:
        inside_word = text[i - 1].isascii() and text[i].isascii() and " " not in text[i - 1 : i + 1]
        return text[i] not in _NO_LINE_START and not inside_word

    candidates = [i for i in range(1, len(text)) if allowed(i)]
    after_punctuation = [i for i in candidates if text[i - 1] in _BREAK_AFTER and abs(i - middle) <= 6]
    best = min(after_punctuation or candidates, key=lambda i: abs(i - middle))
    return text[:best].rstrip() + "\\N" + text[best:].lstrip()


def _ass_time(seconds: float) -> str:
    centiseconds = round(seconds * 100)
    h, rest = divmod(centiseconds, 360000)
    m, rest = divmod(rest, 6000)
    s, cs = divmod(rest, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _ass(timeline: Timeline, font: str) -> str:
    """The subtitles as an ASS file: white, in `font`, outlined, at the bottom."""
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font},54,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,3,0,2,80,80,36,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    for cue in timeline.cues:
        text = cue.text.replace("\\", "＼").replace("{", "｛").replace("}", "｝")
        events.append(f"Dialogue: 0,{_ass_time(cue.start)},{_ass_time(cue.end)},Default,,0,0,0,,{_wrap(text)}")
    return header + "\n".join(events) + "\n"


def _write_concat_list(timeline: Timeline, frames: list[Path], path: Path) -> None:
    lines = ["ffconcat version 1.0"]
    for timed, frame in zip(timeline.shots, frames):
        lines += [f"file '{frame}'", f"duration {timed.end - timed.start:.3f}"]
    lines.append(f"file '{frames[-1]}'")  # the concat demuxer ignores the last duration otherwise
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _encode(work: Path, seconds: float) -> None:
    command = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", "frames.txt",
        "-i", "audio.wav",
        "-map", "0:v", "-map", "1:a",
        "-vf", f"fps={FPS},format=yuv420p,subtitles=subtitles.ass",
        "-t", f"{seconds:.3f}",
        "-c:a", "aac", "-b:a", "128k",
        "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-tune", "stillimage",
        "-profile:v", "high", "-movflags", "+faststart",
        str(OUTPUT),
    ]  # fmt: skip
    _run(command, "ffmpeg failed", cwd=work)


def _probe(video: Path) -> tuple[float, int]:
    """The video's length in seconds, and how many audio streams it has."""
    output = _run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
         "-of", "default=noprint_wrappers=1", str(video)],
        f"ffprobe could not read {video}",
    )  # fmt: skip
    values = dict(line.split("=", 1) for line in output.splitlines() if line.startswith("duration="))
    audio_tracks = output.splitlines().count("codec_type=audio")
    return float(values["duration"]), audio_tracks


if __name__ == "__main__":
    main()
