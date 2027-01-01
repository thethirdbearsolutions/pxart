"""A rewrite that drops a repeated @anim line's settings or merges @variant blocks says what went (PX-103)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pxart  # noqa: E402


def run(capsys, *argv):
    try:
        pxart.main([str(a) for a in argv])
        code = 0
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
    finally:
        pxart.DRY["run"] = False
    return code, capsys.readouterr().out


HERO = """pxart 1
k #000000
w #ffffff

# slow walk
@anim walk/right ms=140 pivot=7,23
# faster walk
@anim walk/right repeat=2 ms=90

@frame walk/right/0
kw
wk

@frame walk/right/1
wk
kw
"""

PAL = """pxart 1
k #000000
t #3a6a9a

# dusk first
@variant night
t #2a4a6a

# night again
@variant night
k #101010
"""


def test_flip_warns_of_the_pivot_it_drops_and_says_to_place_it_again(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    code, out = run(capsys, "flip", p)
    assert code == 0
    assert (f"WARNING: {p}: @anim walk/right is on lines 6 and 8, and writing hero.px keeps one line, with repeat=2 "
            f"ms=90: it drops line 6's ms=140 pivot=7,23, the comment above line 6; its pivot was for the art before "
            f"this edit moved it: place it again with pxart anim-set {p}:walk/right pivot=X,Y") in out
    assert "pivot=7,23" not in p.read_text()


def test_a_dry_run_says_would_drop_gives_the_anim_set_to_run_first_and_writes_nothing(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    code, out = run(capsys, "flip", p, "--dry-run")
    assert code == 0 and "it would drop line 6's ms=140 pivot=7,23" in out
    fix = f"pxart anim-set {p}:walk/right repeat=2 ms=90 pivot=7,23"
    assert f"to keep its pivot, which this edit moves the art from, run {fix} first, then this edit" in out
    assert p.read_text() == HERO
    code, out = run(capsys, *fix.split()[1:])
    assert code == 0 and "(one line with every setting" not in out  # the advice, followed, isn't offered again
    code, out = run(capsys, "flip", p)
    assert code == 0 and "@anim walk/right repeat=2 ms=90 pivot=-6,23" in p.read_text()  # mirrored with the art


def test_an_edit_that_moves_no_pixel_gives_every_setting_and_names_the_output(tmp_path, capsys):
    p, o = tmp_path / "hero.px", tmp_path / "out.px"
    p.write_text(HERO)
    code, out = run(capsys, "palette", p, "--add", "z=#ff00ff", "-o", o)
    assert code == 0
    assert (f"writing out.px keeps one line, with repeat=2 ms=90: it drops line 6's ms=140 pivot=7,23, the comment "
            f"above line 6 (one line with every setting, the later value where lines disagree: pxart anim-set "
            f"{o}:walk/right repeat=2 ms=90 pivot=7,23)") in out


def test_an_edit_that_changes_nothing_leaves_the_file_as_it_is(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    code, out = run(capsys, "frames", p, "--move", "walk/right/1", "--after", "walk/right/0")
    assert code == 0 and f"no change: {p}" in out and "WARNING" not in out
    assert p.read_text() == HERO


def test_anim_set_names_the_setting_only_the_earlier_line_had(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    code, out = run(capsys, "anim-set", f"{p}:walk/right", "ms=140")
    assert code == 0
    assert "keeps one line, with repeat=2 ms=140: it drops line 6's pivot=7,23" in out
    assert f"pxart anim-set {p}:walk/right repeat=2 ms=140 pivot=7,23)" in out


def test_a_repeat_that_sets_nothing_else_and_has_no_comment_is_dropped_quietly(tmp_path, capsys):
    p = tmp_path / "s.px"
    p.write_text(HERO.replace("# slow walk\n", "").replace("ms=140 pivot=7,23", "ms=90"))
    code, out = run(capsys, "flip", p)
    assert code == 0 and "WARNING" not in out


def test_palette_add_of_a_color_a_key_has_writes_nothing(tmp_path, capsys):
    p = tmp_path / "pal.px"
    p.write_text(PAL)
    code, out = run(capsys, "palette", p, "--variant", "night", "--add", "t=#2a4a6a")
    assert code == 0
    assert f"t is already #2a4a6a in night; unchanged; no change: {p}" in out and "wrote" not in out
    assert p.read_text() == PAL


def test_palette_add_that_merges_the_blocks_warns_of_the_comment_and_color_it_drops(tmp_path, capsys):
    p = tmp_path / "pal.px"
    p.write_text(PAL + "t #202020\n")
    code, out = run(capsys, "palette", p, "--add", "z=#ff00ff")
    assert code == 0
    assert (f"WARNING: {p}: @variant night is on lines 6 and 10, and writing pal.px puts its key lines under one "
            "@variant night: it drops line 7's t #2a4a6a, the comment above line 6") in out
    night = pxart.parse(p, palette_only=True).variants["night"]
    assert night["t"] == pxart.hex2rgba("#202020")  # the color pxart drew before is the one kept


def test_palette_order_warns_too(tmp_path, capsys):
    p = tmp_path / "pal.px"
    p.write_text(PAL)
    code, out = run(capsys, "palette", p, "--order", "t,k")
    assert code == 0 and "it drops the comment above line 6" in out


def test_blocks_merged_with_nothing_lost_is_a_note(tmp_path, capsys):
    p = tmp_path / "pal.px"
    p.write_text(PAL.replace("# dusk first\n", "").replace("# night again\n", ""))
    code, out = run(capsys, "palette", p, "--add", "z=#ff00ff")
    assert code == 0 and "WARNING" not in out
    assert f"note: {p}: @variant night is on lines 5 and 8, and writing pal.px puts its key lines under one" in out


def test_anim_set_still_merges_two_lines_when_the_settings_read_stay(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    code, out = run(capsys, "anim-set", f"{p}:walk/right", "repeat=2", "ms=90")
    assert code == 0 and "wrote" in out
    assert p.read_text().count("@anim walk/right") == 1


def test_paint_doesnt_call_the_pivot_stale(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    code, out = run(capsys, "set", f"{p}:walk/right/0", "w", "0,0")
    assert code == 0 and "place it again" not in out
    assert f"pxart anim-set {p}:walk/right repeat=2 ms=90 pivot=7,23)" in out


def test_a_dry_run_into_a_new_file_says_to_fix_the_source_first(tmp_path, capsys):
    p, o = tmp_path / "hero.px", tmp_path / "out.px"
    p.write_text(HERO)
    code, out = run(capsys, "palette", p, "--add", "z=#ff00ff", "-o", o, "--dry-run")
    assert code == 0 and f"run pxart anim-set {p}:walk/right repeat=2 ms=90 pivot=7,23 first, then this edit" in out
    assert not o.exists()


def test_comments_above_a_repeated_variant_key_or_still_line_are_named(tmp_path, capsys):
    p = tmp_path / "pal.px"
    p.write_text(PAL.replace("t #2a4a6a", "# eyes glow\nt #2a4a6a") + "t #202020\n")
    code, out = run(capsys, "palette", p, "--add", "z=#ff00ff")
    assert "the comment above line 8" in out  # above the earlier t line
    s = tmp_path / "s.px"
    s.write_text("pxart 1\nk #000000\n\n# icons\n@still ui\n@still ui\n\n@frame ui/0\nk\n")
    code, out = run(capsys, "palette", s, "--add", "z=#ff00ff")
    assert f"WARNING: {s}: @still ui is on lines 5 and 6, and writing s.px keeps one line: it drops the comment above line 5" in out


def test_a_setting_or_color_the_edit_itself_changes_isnt_called_dropped(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("# slow walk\n", ""))
    code, out = run(capsys, "anim-set", f"{p}:walk/right", "ms=100")
    assert "drops line 5's pivot=7,23" in out and "ms=140" not in out
    q = tmp_path / "pal.px"
    q.write_text(PAL.replace("# dusk first\n", "") + "t #202020\n")
    code, out = run(capsys, "palette", q, "--variant", "night", "--add", "t=#2a4a6a")
    assert "#202020" not in out and "WARNING" not in out  # merged with nothing lost: a note


def test_a_dry_run_says_would_put(tmp_path, capsys):
    p = tmp_path / "pal.px"
    p.write_text(PAL)
    code, out = run(capsys, "palette", p, "--add", "z=#ff00ff", "--dry-run")
    assert "would put its key lines under one @variant night: it would drop the comment above line 6" in out
