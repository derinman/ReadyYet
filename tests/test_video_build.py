"""The video build's pure parts (RY_28): how long each scene stays on screen,
the scene list, and the checks on its inputs and its output. Rendering itself
needs ffmpeg and a browser, so it is not part of pytest; running
`uv run --group stills video` checks its own result."""

from pathlib import Path

import pytest

from readyyet.video.build import (
    SCENES,
    BuildFailed,
    choose_font,
    Scene,
    Shot,
    input_problems,
    output_problems,
    plan,
    scene_seconds,
)
from readyyet.video.stills import STILLS
from readyyet.video.music import MusicMissing, music_mix, music_track
from readyyet.video.voice import voice_cache_key


def test_a_scene_lasts_one_second_per_five_characters_plus_one_and_a_half():
    twenty = "市集裡排隊等餐，大家只能回去一直問好了沒"
    assert len(twenty) == 20
    assert scene_seconds(twenty) == pytest.approx(5.5)


def test_line_breaks_and_spaces_are_not_read_so_they_add_no_time():
    assert scene_seconds("市集裡排隊等餐，\n\n大家只能回去 一直問好了沒\n") == pytest.approx(5.5)


def test_a_scene_can_set_its_own_duration():
    assert scene_seconds("很短", override=12) == pytest.approx(12)


def test_the_scenes_run_problem_flow_happy_error_design_security_next():
    assert [scene.narration for scene in SCENES] == [
        "01-problem.txt",
        "02-flow-diagram.txt",
        "03-happy-path.txt",
        "04-error-path.txt",
        "05-design-choice.txt",
        "06-security-diagram.txt",
        "07-next-steps.txt",
    ]


def test_the_diagram_scenes_show_the_shared_svgs():
    by_name = {scene.narration: scene for scene in SCENES}
    assert [shot.diagram for shot in by_name["02-flow-diagram.txt"].shots] == ["core-flow.svg"]
    assert [shot.diagram for shot in by_name["06-security-diagram.txt"].shots] == ["security.svg"]


def test_the_happy_and_error_paths_show_the_stills_in_flow_order():
    by_name = {scene.narration: scene for scene in SCENES}
    assert [shot.still for shot in by_name["03-happy-path.txt"].shots] == [
        "01-vendor-sign-in.png",
        "02-vendor-qr-code.png",
        "03-board-waiting.png",
        "06-board-ready.png",
        "07-board-collected.png",
    ]
    assert [shot.still for shot in by_name["04-error-path.txt"].shots] == [
        "04-vendor-ready-refused.png",
        "05-vendor-ready-after-claim.png",
    ]


def test_every_still_appears_in_the_video():
    shown = {shot.still for scene in SCENES for shot in scene.shots}
    assert {still.filename for still in STILLS} <= shown


def test_every_shot_shows_exactly_one_thing():
    for scene in SCENES:
        assert scene.shots, scene.narration
        for shot in scene.shots:
            assert [shot.still, shot.diagram, shot.card].count(None) == 2, shot


TWO_SCENES = (
    Scene("a.txt", (Shot(card="開場"),)),
    Scene("b.txt", (Shot(still="01-vendor-sign-in.png"), Shot(still="02-vendor-qr-code.png"))),
)


def test_each_narration_line_becomes_a_subtitle_cue_timed_by_its_length(tmp_path: Path):
    (tmp_path / "a.txt").write_text("一二三四五\n", encoding="utf-8")
    (tmp_path / "b.txt").write_text("一二三四五六七八九十\n\n一二三四五六七八九十\n", encoding="utf-8")

    timeline = plan(tmp_path, TWO_SCENES)

    # a: 5 characters -> 2.5 s. b: 20 characters -> 5.5 s, split evenly by length.
    assert [(c.start, c.end, c.text) for c in timeline.cues] == [
        (pytest.approx(0), pytest.approx(2.5), "一二三四五"),
        (pytest.approx(2.5), pytest.approx(5.25), "一二三四五六七八九十"),
        (pytest.approx(5.25), pytest.approx(8.0), "一二三四五六七八九十"),
    ]
    assert timeline.seconds == pytest.approx(8.0)


def test_a_scenes_shots_share_its_cues_in_order(tmp_path: Path):
    (tmp_path / "a.txt").write_text("一二三四五", encoding="utf-8")
    (tmp_path / "b.txt").write_text("一二三四五六七八九十\n一二三四五六七八九十", encoding="utf-8")

    timeline = plan(tmp_path, TWO_SCENES)

    assert [(s.shot.card or s.shot.still, s.start, s.end) for s in timeline.shots] == [
        ("開場", pytest.approx(0), pytest.approx(2.5)),
        ("01-vendor-sign-in.png", pytest.approx(2.5), pytest.approx(5.25)),
        ("02-vendor-qr-code.png", pytest.approx(5.25), pytest.approx(8.0)),
    ]


def test_editing_a_narration_file_changes_its_subtitle_and_its_timing(tmp_path: Path):
    (tmp_path / "a.txt").write_text("一二三四五", encoding="utf-8")
    (tmp_path / "b.txt").write_text("一二三\n四五六", encoding="utf-8")
    before = plan(tmp_path, TWO_SCENES)

    (tmp_path / "a.txt").write_text("一二三四五六七八九十", encoding="utf-8")
    after = plan(tmp_path, TWO_SCENES)

    assert after.cues[0].text == "一二三四五六七八九十"
    assert after.cues[0].end == pytest.approx(3.5)
    assert after.seconds == pytest.approx(before.seconds + 1)


def test_a_narration_file_can_set_its_scenes_duration_with_a_header_line(tmp_path: Path):
    scenes = (Scene("a.txt", (Shot(card="開場"),)),)
    (tmp_path / "a.txt").write_text("# 秒數: 10\n一\n一二三", encoding="utf-8")

    timeline = plan(tmp_path, scenes)

    assert [(c.start, c.end, c.text) for c in timeline.cues] == [
        (pytest.approx(0), pytest.approx(2.5), "一"),
        (pytest.approx(2.5), pytest.approx(10), "一二三"),
    ]
    assert timeline.seconds == pytest.approx(10)


def test_the_duration_header_accepts_a_fraction_and_a_full_width_colon(tmp_path: Path):
    scenes = (Scene("a.txt", (Shot(card="開場"),)),)
    (tmp_path / "a.txt").write_text("# 暫定稿\n#秒數：7.5\n一二三", encoding="utf-8")

    assert plan(tmp_path, scenes).seconds == pytest.approx(7.5)


def test_lines_starting_with_a_hash_are_notes_not_subtitles(tmp_path: Path):
    (tmp_path / "a.txt").write_text("# 暫定稿，作者會改寫\n一二三四五", encoding="utf-8")
    (tmp_path / "b.txt").write_text("一二三\n四五六", encoding="utf-8")

    timeline = plan(tmp_path, TWO_SCENES)

    assert timeline.cues[0].text == "一二三四五"
    assert timeline.cues[0].end == pytest.approx(2.5)


DIAGRAM_SCENES = (
    Scene("a.txt", (Shot(diagram="core-flow.svg"),)),
    Scene("b.txt", (Shot(still="01-vendor-sign-in.png"), Shot(still="02-vendor-qr-code.png"))),
)


@pytest.fixture
def inputs(tmp_path: Path) -> dict[str, Path]:
    """A complete set of inputs for DIAGRAM_SCENES; tests take pieces away."""
    folders = {name: tmp_path / name for name in ("stills", "diagrams", "narration")}
    for folder in folders.values():
        folder.mkdir()
    (folders["stills"] / "01-vendor-sign-in.png").write_bytes(b"png")
    (folders["stills"] / "02-vendor-qr-code.png").write_bytes(b"png")
    (folders["diagrams"] / "core-flow.svg").write_text("<svg/>")
    (folders["narration"] / "a.txt").write_text("流程圖", encoding="utf-8")
    (folders["narration"] / "b.txt").write_text("登入\n發號碼牌", encoding="utf-8")
    return folders


def problems(inputs: dict[str, Path]) -> list[str]:
    return input_problems(inputs["stills"], inputs["diagrams"], inputs["narration"], DIAGRAM_SCENES)


def test_complete_inputs_have_no_problems(inputs):
    assert problems(inputs) == []


def test_a_missing_still_is_named_with_the_command_that_makes_it(inputs):
    (inputs["stills"] / "02-vendor-qr-code.png").unlink()
    [problem] = problems(inputs)
    assert "02-vendor-qr-code.png" in problem
    assert "uv run --group stills stills" in problem


def test_an_empty_still_counts_as_missing(inputs):
    (inputs["stills"] / "01-vendor-sign-in.png").write_bytes(b"")
    [problem] = problems(inputs)
    assert "01-vendor-sign-in.png" in problem


def test_a_missing_diagram_is_named(inputs):
    (inputs["diagrams"] / "core-flow.svg").unlink()
    [problem] = problems(inputs)
    assert "core-flow.svg" in problem


def test_a_missing_or_blank_narration_file_is_named(inputs):
    (inputs["narration"] / "a.txt").unlink()
    (inputs["narration"] / "b.txt").write_text("\n  \n", encoding="utf-8")
    found = problems(inputs)
    assert len(found) == 2
    assert "a.txt" in found[0]
    assert "b.txt" in found[1]


def test_a_scene_needs_a_subtitle_line_for_each_of_its_shots(inputs):
    (inputs["narration"] / "b.txt").write_text("只有一行", encoding="utf-8")
    [problem] = problems(inputs)
    assert "b.txt" in problem
    assert "2" in problem


def test_a_duration_header_without_a_number_is_named(inputs):
    (inputs["narration"] / "a.txt").write_text("# 秒數: 十\n流程圖", encoding="utf-8")
    [problem] = problems(inputs)
    assert "a.txt" in problem
    assert "秒數" in problem


MIB = 1024 * 1024


def test_a_four_minute_video_with_one_audio_track_under_25_mib_passes():
    assert output_problems(size_bytes=12 * MIB, seconds=240, audio_tracks=1) == []


def test_exactly_25_mib_passes_and_one_byte_more_fails():
    assert output_problems(size_bytes=25 * MIB, seconds=240, audio_tracks=1) == []
    [problem] = output_problems(size_bytes=25 * MIB + 1, seconds=240, audio_tracks=1)
    assert "25 MiB" in problem


def test_shorter_than_3_minutes_fails_and_3_minutes_passes():
    assert output_problems(size_bytes=MIB, seconds=180, audio_tracks=1) == []
    [problem] = output_problems(size_bytes=MIB, seconds=179.9, audio_tracks=1)
    assert "3" in problem and "179.9" in problem


def test_longer_than_5_minutes_fails_and_5_minutes_passes():
    assert output_problems(size_bytes=MIB, seconds=300, audio_tracks=1) == []
    [problem] = output_problems(size_bytes=MIB, seconds=300.5, audio_tracks=1)
    assert "5" in problem and "300.5" in problem


def test_a_video_with_no_audio_track_fails_because_it_must_have_a_voice():
    [problem] = output_problems(size_bytes=MIB, seconds=240, audio_tracks=0)
    assert "audio" in problem


def test_a_video_with_two_audio_tracks_fails():
    [problem] = output_problems(size_bytes=MIB, seconds=240, audio_tracks=2)
    assert "2 audio tracks" in problem


def test_every_problem_is_reported_at_once():
    assert len(output_problems(size_bytes=30 * MIB, seconds=400, audio_tracks=0)) == 3


FC_LIST_CJK = "Noto Sans CJK TC,Noto Sans CJK TC Medium\nNoto Sans Mono CJK TC\nDejaVu Sans\n"
FC_LIST_TC = "DejaVu Sans\nNoto Sans TC,Noto Sans TC Thin\n"


def test_the_build_uses_noto_sans_cjk_tc_when_it_is_installed():
    assert choose_font(FC_LIST_CJK) == "Noto Sans CJK TC"


def test_the_build_also_accepts_noto_sans_tc():
    assert choose_font(FC_LIST_TC) == "Noto Sans TC"


def test_no_traditional_chinese_noto_font_means_no_font():
    assert choose_font("DejaVu Sans\nNoto Sans Mono CJK TC\n") is None


# --- The voice (RY_32): timing comes from each line's audio. -----------------


def test_with_a_voice_each_cue_lasts_its_audio_plus_a_short_pause(tmp_path: Path):
    (tmp_path / "a.txt").write_text("一二三四五\n", encoding="utf-8")
    (tmp_path / "b.txt").write_text("一二三\n四五六七八九\n", encoding="utf-8")
    voice = {"一二三四五": 2.0, "一二三": 1.2, "四五六七八九": 3.5}

    timeline = plan(tmp_path, TWO_SCENES, voice)

    # 2.0 + 0.3, then 1.2 + 0.3, then 3.5 + 0.3.
    assert [(c.start, c.end, c.text) for c in timeline.cues] == [
        (pytest.approx(0), pytest.approx(2.3), "一二三四五"),
        (pytest.approx(2.3), pytest.approx(3.8), "一二三"),
        (pytest.approx(3.8), pytest.approx(7.6), "四五六七八九"),
    ]
    assert timeline.seconds == pytest.approx(7.6)


def test_a_duration_header_shorter_than_the_voice_stops_the_build(tmp_path: Path):
    scenes = (Scene("a.txt", (Shot(card="開場"),)),)
    (tmp_path / "a.txt").write_text("# 秒數: 4\n一二三\n四五六", encoding="utf-8")

    # 2.0 + 0.3 + 2.0 + 0.3 = 4.6 s of voice does not fit in 4 s.
    with pytest.raises(BuildFailed) as failure:
        plan(tmp_path, scenes, {"一二三": 2.0, "四五六": 2.0})

    assert "a.txt" in str(failure.value)
    assert "4.6" in str(failure.value)


def test_a_longer_duration_header_stretches_the_voiced_cues_in_proportion(tmp_path: Path):
    scenes = (Scene("a.txt", (Shot(card="開場"),)),)
    (tmp_path / "a.txt").write_text("# 秒數: 9.2\n一二三\n四五六", encoding="utf-8")

    timeline = plan(tmp_path, scenes, {"一二三": 2.0, "四五六": 2.0})

    assert [(c.start, c.end) for c in timeline.cues] == [
        (pytest.approx(0), pytest.approx(4.6)),
        (pytest.approx(4.6), pytest.approx(9.2)),
    ]


def test_in_a_mixed_build_a_scene_with_no_voice_falls_back_to_reading_speed(tmp_path: Path):
    (tmp_path / "a.txt").write_text("一二三四五\n", encoding="utf-8")
    (tmp_path / "b.txt").write_text("一二三\n四五六七八九\n", encoding="utf-8")

    # Only scene a has a voice; scene b has none of its lines in it.
    timeline = plan(tmp_path, TWO_SCENES, {"一二三四五": 2.0})

    # a: 2.0 + 0.3. b: 9 characters / 5 + 1.5 = 3.3 s, shared 3 : 6.
    assert [(c.start, c.end, c.text) for c in timeline.cues] == [
        (pytest.approx(0), pytest.approx(2.3), "一二三四五"),
        (pytest.approx(2.3), pytest.approx(3.4), "一二三"),
        (pytest.approx(3.4), pytest.approx(5.6), "四五六七八九"),
    ]
    assert timeline.seconds == pytest.approx(5.6)


def test_a_scene_with_only_some_lines_voiced_stops_the_build_naming_the_line(tmp_path: Path):
    scenes = (Scene("a.txt", (Shot(card="開場"),)),)
    (tmp_path / "a.txt").write_text("一二三\n四五六", encoding="utf-8")

    with pytest.raises(BuildFailed) as failure:
        plan(tmp_path, scenes, {"一二三": 2.0})

    assert "a.txt" in str(failure.value)
    assert "四五六" in str(failure.value)


def test_the_voice_cache_key_changes_with_the_text_the_voice_or_the_speed():
    key = voice_cache_key("餐好了，手機會叫你。", "zh-TW-HsiaoChenNeural", "+10%")

    assert key == voice_cache_key("餐好了，手機會叫你。", "zh-TW-HsiaoChenNeural", "+10%")
    assert key != voice_cache_key("餐好了，手機會叫你！", "zh-TW-HsiaoChenNeural", "+10%")
    assert key != voice_cache_key("餐好了，手機會叫你。", "zh-TW-HsiaoYuNeural", "+10%")
    assert key != voice_cache_key("餐好了，手機會叫你。", "zh-TW-HsiaoChenNeural", "+15%")


# --- Background music (RY_35) ---------------------------------------------------


def test_the_music_plays_19_db_below_the_voice():
    # A voice at -16 LUFS and a track mastered at -14 LUFS: the track must come
    # down 21 dB to sit at -35 LUFS, 19 dB under the voice.
    mix = music_mix(video_seconds=185, track_seconds=262, voice_lufs=-16, track_lufs=-14)

    assert mix.gain_db == pytest.approx(-21)


def test_the_music_fades_in_over_2_seconds_and_out_over_the_last_3():
    mix = music_mix(video_seconds=185, track_seconds=262, voice_lufs=-16, track_lufs=-14)

    assert mix.fade_in_seconds == pytest.approx(2)
    assert mix.fade_out_seconds == pytest.approx(3)
    assert mix.fade_out_start == pytest.approx(182)


def test_a_track_shorter_than_the_video_loops_until_the_video_ends():
    # 3 × 70 s = 210 s covers a 185 s video; 2 × 70 s = 140 s does not.
    assert music_mix(video_seconds=185, track_seconds=70, voice_lufs=-16, track_lufs=-14).plays == 3
    assert music_mix(video_seconds=185, track_seconds=150, voice_lufs=-16, track_lufs=-14).plays == 2


def test_a_track_as_long_as_the_video_or_longer_plays_once():
    assert music_mix(video_seconds=185, track_seconds=262, voice_lufs=-16, track_lufs=-14).plays == 1
    assert music_mix(video_seconds=185, track_seconds=185, voice_lufs=-16, track_lufs=-14).plays == 1


def test_the_track_is_whichever_track_file_is_in_the_music_folder(tmp_path: Path):
    (tmp_path / "SOURCE.md").write_text("出處與授權", encoding="utf-8")
    (tmp_path / "track.mp3").write_bytes(b"ID3")

    assert music_track(tmp_path) == tmp_path / "track.mp3"


def test_no_track_or_an_empty_one_stops_the_build_naming_the_folder(tmp_path: Path):
    with pytest.raises(MusicMissing) as failure:
        music_track(tmp_path)
    assert str(tmp_path) in str(failure.value)

    (tmp_path / "track.ogg").write_bytes(b"")
    with pytest.raises(MusicMissing):
        music_track(tmp_path)


def test_two_tracks_stop_the_build_because_the_choice_would_be_a_guess(tmp_path: Path):
    (tmp_path / "track.ogg").write_bytes(b"OggS")
    (tmp_path / "track.mp3").write_bytes(b"ID3")

    with pytest.raises(MusicMissing) as failure:
        music_track(tmp_path)
    assert "track.mp3" in str(failure.value) and "track.ogg" in str(failure.value)
