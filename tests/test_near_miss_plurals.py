"""A known section's plural or long-hand (@animation, @variants) counts as a near miss; a known name with another word
after it (a game's @frameset, @rampart) doesn't (PX-100)."""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pxart  # noqa: E402


def run(capsys, *argv):
    try:
        pxart.main([*map(str, argv)])
        code = 0
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
        if isinstance(e.code, str):
            return code, capsys.readouterr().out + e.code
    got = capsys.readouterr()
    return code, got.out + got.err


WALK = "pxart 1\n. transparent\no #000000\n{line}\n@frame walk/0\no.\n@frame walk/1\n.o\n"


@pytest.mark.parametrize("line,meant", [
    ("@animation walk ms=120", "@anim"), ("@animations walk ms=120", "@anim"), ("@Animation walk ms=120", "@anim"),
    ("@anims walk ms=120", "@anim"), ("@animate walk ms=120", "@anim"), ("@animated walk ms=120", "@anim"), ("@variants night", "@variant"),
    ("@palettes pal.px", "@palette"), ("@ramps bark o", "@ramp"), ("@stills walk", "@still"),
])
def test_a_plural_or_long_hand_is_a_near_miss_in_check_and_render(tmp_path, capsys, monkeypatch, line, meant):
    monkeypatch.chdir(tmp_path)
    pathlib.Path("w.px").write_text(WALK.format(line=line))
    word = line.split()[0]
    code, out = run(capsys, "check", "w.px")
    assert code == 0 and f"line 4: unknown section {word} (did you mean {meant}? as written, it does nothing)" in out
    code, out = run(capsys, "check", "--strict", "w.px")
    assert code == 1 and f"E_UNKNOWN_SECTION: unknown section {word} (did you mean {meant}?)" in out
    code, out = run(capsys, "render", "w.px", "-o", "w.png")
    assert code == 0 and "WARNING" in out and f"line 4: {line} isn't a section pxart reads (did you mean {meant}?)" in out


def test_frames_is_still_a_near_miss_for_frame(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    pathlib.Path("w.px").write_text(WALK.format(line="@anim walk ms=90").replace("@frame walk/1", "@frames walk/1"))
    code, out = run(capsys, "render", "w.px", "-o", "w.png")
    assert code == 0 and "@frames walk/1 isn't a section pxart reads (did you mean @frame?)" in out


@pytest.mark.parametrize("line", ["@frameset 0 1", "@rampart 3", "@stillframe idle", "@variantset a", "@keyframes 0 2",
                                  "@subframe a", "@nightvariant n", "@basepalette p", "@keyframe2 x", "@frameset2 y",
                                  "@animator a", "@anim_events e"])
def test_a_known_name_with_another_word_after_it_is_a_games_own(tmp_path, capsys, monkeypatch, line):
    monkeypatch.chdir(tmp_path)
    pathlib.Path("w.px").write_text(WALK.format(line=line))
    word = line.split()[0]
    code, out = run(capsys, "check", "w.px")
    assert code == 0 and "did you mean" not in out
    assert f"unknown section {word} (pxart reads @frame @palette @ramp @variant @anim @still)" in out
    code, out = run(capsys, "render", "w.px", "-o", "w.png")
    assert code == 0 and "WARNING" not in out
    for w in ["anim", "sheet"]:
        code, out = run(capsys, w, "w.px:walk", "-o", f"w.{'gif' if w == 'anim' else 'png'}")
        assert code == 0 and "WARNING" not in out, out


def test_typos_still_read_as_before():
    assert pxart.near_sections("@anmi") == ["@anim"]
    assert pxart.near_sections("@varient") == ["@variant"]
    assert pxart.near_sections("@framee") == ["@frame"]
    assert pxart.near_sections("@hitbox") == [] and pxart.near_sections("@flicker") == []


def test_typos_with_one_letter_in_front_still_count():
    assert pxart.near_sections("@aanim") == ["@anim"]


def test_the_warning_on_a_section_with_no_lines_under_it_says_it(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    pathlib.Path("w.px").write_text(WALK.format(line="@animation walk ms=120"))
    code, out = run(capsys, "render", "w.px", "-o", "w.png")
    assert "doesn't read it (an edit leaves it as written)" in out


@pytest.mark.parametrize("word,meant", [
    ("@framess", "@frame"), ("@rampss", "@ramp"), ("@variantss", "@variant"), ("@stillll", "@still"),
    ("@animms", "@anim"), ("@framesz", "@frame"), ("@ffframe", "@frame"), ("@aaanim", "@anim"), ("@frames2", "@frame"),
    ("@anim_ms", "@anim"), ("@animaton", "@anim"), ("@aniamtion", "@anim"), ("@animtions", "@anim"),
    ("@animationn", "@anim"), ("@animates", "@anim"),
])
def test_doubled_letters_and_long_form_typos_are_still_near_misses(word, meant):
    assert pxart.near_sections(word)[0] == meant


def test_a_doubled_letter_section_still_warns_and_points_a_missing_frame_at_it(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    pathlib.Path("w.px").write_text(WALK.format(line="@anim walk ms=90").replace("@frame walk/1", "@framess walk/1"))
    code, out = run(capsys, "render", "w.px", "-o", "w.png")
    assert code == 0 and "@framess walk/1 isn't a section pxart reads (did you mean @frame?)" in out


@pytest.mark.parametrize("word", ["@framepalette", "@stillanim", "@animframe", "@fontation"])
def test_two_known_names_together_or_a_long_ending_of_another_name_are_not_near_misses(word):
    assert pxart.near_sections(word) == []
