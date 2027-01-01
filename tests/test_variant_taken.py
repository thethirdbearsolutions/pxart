"""A section inside a @variant block that takes its key lines is noted by check and warned by render/sheet/anim
(PX-104)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pxart  # noqa: E402


def run(capsys, *argv):
    pxart.WARNED.clear()
    try:
        pxart.main([str(a) for a in argv])
        code = 0
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
    return code, capsys.readouterr().out


LAMP = """pxart 1
k #000000
y #ffd040
b #3a6a9a

@variant night
@hitbox 2 4 12 12
y #806020
b #1a2a4a

@frame lamp
kyk
kbk
"""
SAID = ("line 7: @hitbox under @variant night (line 6) takes the key lines y b below it, so night leaves them in "
        "their base colors: move @hitbox below night's key lines")


def test_check_notes_the_section_and_the_keys_it_took(tmp_path, capsys):
    p = tmp_path / "lamp.px"
    p.write_text(LAMP)
    code, out = run(capsys, "check", p)
    assert code == 0 and f"{p}: {SAID}" in out


def test_render_sheet_and_anim_in_night_warn(tmp_path, capsys):
    p = tmp_path / "lamp.px"
    p.write_text(LAMP)
    for argv in (["render", p, "--variant", "night", "-o", tmp_path / "n.png"],
                 ["sheet", p, "--variant", "night", "-o", tmp_path / "s.png"],
                 ["anim", p, "--variant", "night", "-o", tmp_path / "a.gif"]):
        code, out = run(capsys, *argv)
        assert code == 0 and f"WARNING: {p}: {SAID}" in out, argv
    code, out = run(capsys, "render", p, "-o", tmp_path / "d.png")
    assert "WARNING" not in out  # the day render draws what it should


def test_a_section_below_the_keys_or_with_no_keys_under_it_is_not_noted(tmp_path, capsys):
    p = tmp_path / "ok.px"
    p.write_text(LAMP.replace("@hitbox 2 4 12 12\ny #806020\nb #1a2a4a\n", "y #806020\nb #1a2a4a\n@hitbox 2 4 12 12\n"))
    code, out = run(capsys, "check", p)
    assert "under @variant" not in out
    code, out = run(capsys, "render", p, "--variant", "night", "-o", tmp_path / "n.png")
    assert "WARNING" not in out


def test_only_the_keys_night_misses_are_named(tmp_path, capsys):
    p = tmp_path / "half.px"
    p.write_text(LAMP.replace("@hitbox 2 4 12 12\ny #806020\n", "y #806020\n@hitbox 2 4 12 12\n"))
    code, out = run(capsys, "check", p)
    assert "line 8: @hitbox under @variant night (line 6) takes the key line b below it, so night leaves it in its base color" in out


def test_a_sprite_is_told_of_its_palette_files_taken_night(tmp_path, capsys):
    (tmp_path / "pal.px").write_text(LAMP.split("\n@frame")[0] + "\n")
    s = tmp_path / "spr.px"
    s.write_text("pxart 1\n@palette pal.px\n\n@frame lamp\nkyk\nkbk\n")
    code, out = run(capsys, "check", s)
    assert code == 0 and "pal.px line 7: @hitbox under @variant night (line 6) takes the key lines y b below it, " \
        "so this file's night leaves them in their base colors" in out
    code, out = run(capsys, "render", s, "--variant", "night", "-o", tmp_path / "n.png")
    assert "WARNING" in out and "so this file's night leaves them in their base colors" in out


def test_two_sections_in_a_row_inside_night_are_one_taking(tmp_path, capsys):
    p = tmp_path / "two.px"
    p.write_text(LAMP.replace("@hitbox 2 4 12 12\n", "@hitbox 2 4 12 12\n@tags light\n"))
    code, out = run(capsys, "check", p)
    assert "line 7: @hitbox under @variant night (line 6) takes the key lines y b below it" in out


def test_a_key_the_sprites_own_night_sets_or_a_lamp_relisted_as_is_is_not_named(tmp_path, capsys):
    (tmp_path / "pal.px").write_text(LAMP.split("\n@frame")[0] + "\n")
    s = tmp_path / "spr.px"
    s.write_text("pxart 1\n@palette pal.px\n\n@variant night\ny #806020\nb #1a2a4a\n\n@frame lamp\nkyk\nkbk\n")
    code, out = run(capsys, "check", s)
    assert code == 0 and "under @variant" not in out
    code, out = run(capsys, "render", s, "--variant", "night", "-o", tmp_path / "n.png")
    assert "WARNING" not in out
    p = tmp_path / "lit.px"
    p.write_text(LAMP.replace("y #806020", "y #ffd040"))  # the flame relisted in its day color: drawn as written
    code, out = run(capsys, "check", p)
    assert "takes the key line b below it" in out


def test_strict_says_the_section_is_inside_night(tmp_path, capsys):
    p = tmp_path / "lamp.px"
    p.write_text(LAMP)
    code, out = run(capsys, "check", "--strict", p)
    assert code == 1 and "unknown section @hitbox (inside @variant night: any key lines under it are its own, not " \
        "night's)" in out


def test_an_edit_that_keeps_the_section_warns_that_the_lines_stay_unread(tmp_path, capsys):
    p = tmp_path / "lamp.px"
    p.write_text(LAMP)
    code, out = run(capsys, "palette", p, "--add", "z=#ff00ff")
    assert code == 0 and f"WARNING: {p}: {SAID}; this edit leaves those key lines under @hitbox, unread (line numbers as the file was " \
        "before it)" in out


def test_a_key_no_frame_draws_isnt_named_and_one_drawn_in_another_color_says_so(tmp_path, capsys):
    p = tmp_path / "lamp.px"
    p.write_text(LAMP.replace("b #1a2a4a", "b #1a2a4a\nq #123456").replace("b #3a6a9a", "b #3a6a9a\nq #654321"))
    code, out = run(capsys, "check", p)
    assert "takes the key lines y b below it" in out  # q is in the palette, but no frame draws it
    (tmp_path / "pal.px").write_text(LAMP.split("\n@frame")[0] + "\n")
    s = tmp_path / "spr.px"  # its own night gives y another color than the line the palette file's section took
    s.write_text("pxart 1\n@palette pal.px\n\n@variant night\ny #202020\n\n@frame lamp\nkyk\nkbk\n")
    code, out = run(capsys, "check", s)
    assert "takes the key lines y b below it, so this file's night doesn't draw them in the colors written there" in out


def test_strict_on_a_bare_section_at_the_end_of_night_gives_no_move_advice(tmp_path, capsys):
    p = tmp_path / "end.px"
    p.write_text(LAMP.replace("@hitbox 2 4 12 12\ny #806020\nb #1a2a4a\n", "y #806020\nb #1a2a4a\n@hitbox 2 4 12 12\n"))
    code, out = run(capsys, "check", "--strict", p)
    assert code == 1 and "move it below" not in out
