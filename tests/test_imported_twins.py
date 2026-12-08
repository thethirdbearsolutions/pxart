"""check notes a sprite's own key that draws as a different imported key in the base and every variant (PX-82): the
blade edge E typed in the shared palette's M color, maybe meant as M. A note, never a failure."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pxart  # noqa: E402

SHARED = "pxart 1\nM #c8ccd8\nk #000000\n@variant night\nM #8890a0\n"


def check(tmp_path, capsys, text, *flags):
    (tmp_path / "shared.px").write_text(SHARED)
    (tmp_path / "s.px").write_text(text)
    try:
        code = pxart.main(["check", *flags, str(tmp_path / "s.px")]) or 0
    except SystemExit as e:
        code = e.code
    return code, capsys.readouterr().out


def test_a_local_key_that_copies_an_imported_key_gets_a_note_with_the_fixes(tmp_path, capsys):
    code, out = check(tmp_path, capsys, "pxart 1\n@palette shared.px\nE #c8ccd8\n@variant night\nE #8890a0\n\nkEM\n")
    assert code == 0
    assert ("local keys draw the same as a different imported key in the base and every variant: E as M #c8ccd8 "
            "(one may be a slip" in out)
    s = str(tmp_path / "s.px")
    assert f"For E: to give E its own color: pxart recolor {s} 'E=#rrggbb'" in out
    assert f"to merge E into M: pxart palette {s} --remove E --to M" in out


def test_a_night_that_tells_them_apart_means_no_note(tmp_path, capsys):
    # E is M's color by day only: at night the import darkens M and E keeps its base color
    _, out = check(tmp_path, capsys, "pxart 1\n@palette shared.px\nE #c8ccd8\n\nkEM\n")
    assert "different imported key" not in out


def test_strict_does_not_fail_it_and_the_same_letter_is_the_older_note(tmp_path, capsys):
    code, out = check(tmp_path, capsys, "pxart 1\n@palette shared.px\nE #000000\n\nkE\n", "--strict")
    assert code == 0 and "E as k #000000" in out
    _, out = check(tmp_path, capsys, "pxart 1\n@palette shared.px\nk #000000\n\nk\n")
    assert "different imported key" not in out and "local keys repeat @palette colors: k" in out


def test_following_the_merge_clears_the_note(tmp_path, capsys):
    check(tmp_path, capsys, "pxart 1\n@palette shared.px\nE #c8ccd8\n@variant night\nE #8890a0\n\nkEM\n")
    assert pxart.main(["palette", str(tmp_path / "s.px"), "--remove", "E", "--to", "M"]) in (0, None)
    capsys.readouterr()
    _, out = check(tmp_path, capsys, (tmp_path / "s.px").read_text())
    assert "different imported key" not in out


def test_an_override_in_another_color_that_copies_a_different_imported_key_is_noted(tmp_path, capsys):
    # local k over the import's k (#000000), drawn as the import's M: the override note alone wouldn't name M
    _, out = check(tmp_path, capsys, "pxart 1\n@palette shared.px\nk #c8ccd8\n@variant night\nk #8890a0\n\nkM\n")
    assert "local keys override @palette colors: k" in out and "k as M #c8ccd8" in out


def test_odd_keys_get_runnable_fixes_and_only_the_first_gets_commands(tmp_path, capsys):
    s = str(tmp_path / "s.px")
    _, out = check(tmp_path, capsys, "pxart 1\n@palette shared.px\n= #c8ccd8\n@variant night\n= #8890a0\n\nk=M\n")
    assert "For =: to merge = into M:" in out and "recolor" not in out  # recolor can't name '='
    _, out = check(tmp_path, capsys, "pxart 1\n@palette shared.px\n- #c8ccd8\n@variant night\n- #8890a0\n\nk-M\n")
    assert f"pxart recolor {s} -- '-=#rrggbb'" in out
    _, out = check(tmp_path, capsys, "pxart 1\n@palette shared.px\nE #c8ccd8\nZ #c8ccd8\n@variant night\nE #8890a0\n"
                   "Z #8890a0\n\nkEZM\n")
    assert "E as M #c8ccd8; Z as M #c8ccd8" in out and "For E:" in out and "For Z:" not in out
