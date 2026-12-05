"""check notes a file's own keys that draw one color in the base and every variant (PX-60): maybe a slip, never a
failure, since stand-in keys a game tells apart by letter can share a color on purpose."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pxart  # noqa: E402


def check(tmp_path, capsys, text, *flags):
    (tmp_path / "h.px").write_text(text)
    try:
        code = pxart.main(["check", *flags, str(tmp_path / "h.px")]) or 0
    except SystemExit as e:
        code = e.code
    return code, capsys.readouterr().out


def test_two_keys_one_color_get_a_note(tmp_path, capsys):
    code, out = check(tmp_path, capsys, "pxart 1\nk #1b1420\no #1b1420\n\nko\n")
    assert code == 0
    assert "local keys share a color in the base and every variant: k o #1b1420 (one may be a slip" in out
    h = str(tmp_path / "h.px")
    assert f"To tell them apart: pxart recolor {h} 'o=#rrggbb'" in out and f"to merge them: pxart palette {h} --remove o --to k" in out


def test_a_variant_that_tells_them_apart_means_no_note(tmp_path, capsys):
    _, out = check(tmp_path, capsys, "pxart 1\ny #ffff00\nY #ffff00\n@variant night\nY #000000\n\nyY\n")
    assert "share a color" not in out


def test_alike_in_every_variant_too_is_noted_and_groups_are_listed(tmp_path, capsys):
    _, out = check(tmp_path, capsys, "pxart 1\na #000000\nb #000000\nc #ffffff\nd #ffffff\ne #ffffff\n"
                   "@variant night\na #000001\nb #000001\n\nabcde\n")
    assert "a b #000000; c d e #ffffff (one may be a slip" in out


def test_strict_does_not_fail_it_and_an_imported_twin_isnt_this_note(tmp_path, capsys):
    code, _ = check(tmp_path, capsys, "pxart 1\nk #1b1420\no #1b1420\n\nko\n", "--strict")
    assert code == 0
    (tmp_path / "pal.px").write_text("pxart 1\nk #1b1420\n")
    _, out = check(tmp_path, capsys, "pxart 1\n@palette pal.px\no #1b1420\n\nko\n")
    assert "share a color" not in out  # one of them imported: not two of the file's own
