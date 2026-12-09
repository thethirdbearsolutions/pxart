"""A comment after a key, @anim, @frame, @variant, @still or @ramp line's value gets an error that says comments go on
their own line, and gives the line without it; the rest of the file reads as if it weren't there (PX-87)."""
import pytest

import pxart



def check(tmp_path, text, capsys):
    p = tmp_path / "s.px"
    p.write_text(text)
    try:
        pxart.main(["check", str(p)])
        code = 0
    except SystemExit as e:
        code = e.code
    return code, capsys.readouterr()


@pytest.mark.parametrize("line,code,kept,said", [
    ("k #2b1d32  # outline", "E_BAD_ROW", "k #2b1d32", "# outline"),
    ("k #2b1d32 #outline", "E_BAD_ROW", "k #2b1d32", "#outline"),
])
def test_key_line(tmp_path, capsys, line, code, kept, said):
    rc, got = check(tmp_path, f"pxart 1\n{line}\n@frame a\nk\n", capsys)
    out = got.out + got.err
    assert rc != 0 and out.count("E_") == 1  # no knock-on error for the key it would have lost
    assert f"{code}: a comment can't follow a line's value: put {said!r} on its own line above {kept!r}" in out


@pytest.mark.parametrize("line,code,kept", [
    ("@anim idle ms=200  # breathing", "E_BAD_ID", "@anim idle ms=200"),
    ("@frame idle/0 ms=200 # slow", "E_BAD_ID", "@frame idle/0 ms=200"),
    ("@still idle # icons", "E_BAD_ID", "@still idle"),
])
def test_anim_frame_still_lines(tmp_path, capsys, line, code, kept):
    frame = "" if line.startswith("@frame") else "@frame idle/0\n"
    rc, got = check(tmp_path, f"pxart 1\nk #2b1d32\n{line}\n{frame}k\n", capsys)
    out = got.out + got.err
    assert rc != 0 and out.count("E_") == 1 and f"{code}: a comment can't follow" in out and repr(kept) in out


def test_variant_and_ramp_lines(tmp_path, capsys):
    rc, got = check(tmp_path, "pxart 1\nk #2b1d32\nj #445566\n@ramp r k j # dark first\n@variant night # dim\n"
                              "k #000000\n@frame a\nkj\n", capsys)
    out = got.out + got.err
    assert out.count("E_") == 2 and "E_BAD_ARG: a comment can't follow" in out and "'@ramp r k j'" in out
    assert out.count("E_BAD_ARG: a comment can't follow") == 2 and "'@variant night'" in out


def test_version_and_palette_lines(tmp_path, capsys):
    (tmp_path / "pal.px").write_text("pxart 1\nk #2b1d32\n")
    rc, got = check(tmp_path, "pxart 1  # v1\n@palette pal.px  # shared\n@frame a\nk\n", capsys)
    out = got.out + got.err
    assert out.count("E_") == 2 and "'pxart 1'" in out and "'@palette pal.px'" in out and "'# shared'" in out


def test_colors_and_slots_are_not_comments(tmp_path, capsys):
    rc, _ = check(tmp_path, "pxart 1\nk #2b1d32 | #ff000080\n@frame a\nk\n", capsys)
    assert rc == 0


def test_review_cases(tmp_path, capsys):
    """PR #72 review 1-4: an unknown section's lines and a @palette path starting with # are left alone; the cut keeps
    an aligned line's color; a slot written without spaces is a key line too."""
    rc, _ = check(tmp_path, "pxart 1\nk #2b1d32\n@meta\nc #ff0000 #primary\n@frame a\nk\n", capsys)
    assert rc == 0
    (tmp_path / "#shared.px").write_text("pxart 1\nk #2b1d32\n")
    rc, got = check(tmp_path, "pxart 1\n@palette #shared.px\n@frame a\nk\n", capsys)
    assert rc == 0, got.out
    rc, got = check(tmp_path, "pxart 1\nk        #ff0000  #ff is red\n@frame a\nk\n", capsys)
    out = got.out + got.err
    assert out.count("E_") == 1 and "above 'k        #ff0000'" in out
    rc, got = check(tmp_path, "pxart 1\nk #2b1d32|#ffffff # c\n@frame a\nk\n", capsys)
    out = got.out + got.err
    assert out.count("E_") == 1 and "above 'k #2b1d32|#ffffff'" in out
