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
SAID = ("line 7: @hitbox under @variant night (line 6) takes the key lines y b below it, so night draws them in base "
        "colors: move @hitbox below night's key lines")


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
    assert "line 8: @hitbox under @variant night (line 6) takes the key line b below it, so night draws it in base color" in out


def test_a_sprite_is_told_of_its_palette_files_taken_night(tmp_path, capsys):
    (tmp_path / "pal.px").write_text(LAMP.split("\n@frame")[0] + "\n")
    s = tmp_path / "spr.px"
    s.write_text("pxart 1\n@palette pal.px\n\n@frame lamp\nkyk\nkbk\n")
    code, out = run(capsys, "check", s)
    assert code == 0 and "pal.px line 7: @hitbox under @variant night (line 6) takes the key lines y b below it, " \
        "so this file's night draws them in base colors" in out
    code, out = run(capsys, "render", s, "--variant", "night", "-o", tmp_path / "n.png")
    assert "WARNING" in out and "so this file's night draws them in base colors" in out
