"""@ramp NAME k1 k2 ... (PX-32): a palette line naming keys dark to light, read and kept by pxart, listed by
palette, and taken as @NAME wherever an option takes keys."""
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pxart  # noqa: E402


def run(*args):
    try:
        return pxart.main([str(a) for a in args]) or 0
    except SystemExit as e:
        return e.code


PAL = """pxart 1
a #2a1a10
b #4a3020
c #7a5030
y #ffe080
Y #fff4c0
@ramp bark a b c
@ramp lumen y Y
"""

TREE = """pxart 1
@palette pal.px
q #203020

aabbcc
yYqqyY
"""


@pytest.fixture
def tree(tmp_path, monkeypatch):
    (tmp_path / "pal.px").write_text(PAL)
    (tmp_path / "tree.px").write_text(TREE)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_ramps_parse_import_and_round_trip(tree):
    pal = pxart.parse(tree / "pal.px", palette_only=True)
    assert pal.ramps == {"bark": ["a", "b", "c"], "lumen": ["y", "Y"]}
    assert pal.text() == PAL  # an untouched file writes back as it was
    doc = pxart.parse(tree / "tree.px")
    assert doc.ramps == {} and doc.all_ramps() == pal.ramps


def test_a_files_own_ramp_wins_over_an_imported_one(tree):
    (tree / "tree.px").write_text(TREE.replace("q #203020\n", "q #203020\n@ramp lumen Y y q\n"))
    assert pxart.parse(tree / "tree.px").all_ramps()["lumen"] == ["Y", "y", "q"]


def test_old_files_read_the_same(tree):
    (tree / "plain.px").write_text("pxart 1\nk #000000\n\nkk\n")
    doc = pxart.parse(tree / "plain.px")
    assert doc.all_ramps() == {} and doc.text() == "pxart 1\nk #000000\n\nkk\n"


@pytest.mark.parametrize("line, code, said", [
    ("@ramp bark a q", "E_UNKNOWN_KEY", "names 'q'"),
    ("@ramp bark a .", "E_UNKNOWN_KEY", "'.' is transparent"),
    ("@ramp 1bark a", "E_BAD_ARG", "starts with a letter"),
    ("@ramp bark abc", "E_BAD_ARG", "'a b c'"),
    ("@ramp bark", "E_BAD_ARG", "a name and its keys"),
    ("@ramp bark a a", "E_BAD_ARG", "names 'a' twice"),
    ("@ramp bark a x=1", "E_BAD_ARG", "a name and its keys"),
])
def test_a_bad_ramp_line_is_an_error_at_its_line(tmp_path, line, code, said):
    p = tmp_path / "r.px"
    p.write_text(f"pxart 1\na #000000\n{line}\n\na\n")
    with pytest.raises(pxart.PxError) as e:
        pxart.parse(p)
    (issue,) = e.value.issues
    assert issue.code == code and issue.line == 3 and said in issue.msg


def test_a_ramp_after_a_grid_and_a_name_twice(tmp_path):
    p = tmp_path / "r.px"
    p.write_text("pxart 1\na #000000\n@ramp x a\n@ramp x a\n\n@frame f\na\n@ramp y a\n")
    with pytest.raises(pxart.PxError) as e:
        pxart.parse(p)
    assert [(i.code, i.line) for i in e.value.issues] == [("E_BAD_ARG", 4), ("E_PALETTE_AFTER_GRID", 8)]


def test_a_ramp_among_a_variants_key_lines_is_an_error(tmp_path):
    p = tmp_path / "r.px"
    p.write_text("pxart 1\na #000000\n@variant night\na #000010\n@ramp x a\n\na\n")
    with pytest.raises(pxart.PxError) as e:
        pxart.parse(p)
    assert [(i.code, i.line) for i in e.value.issues] == [("E_BAD_ARG", 5)]
    assert "the same in every variant" in e.value.issues[0].msg


@pytest.mark.parametrize("argv", [
    ["shade", "tree.px", "--ramp", "bark"],
    ["mask", "tree.px", "--drop-keys", "lumen"],
    ["palette", "tree.px", "--variant", "night", "--derive-from", "base", "--keep-lit", "q,lumen"],
    ["palette", "tree.px", "--variant", "night", "--derive-from", "base", "--lamplit", "bark@0.4"],
])
def test_a_ramps_name_without_its_at_is_refused(tree, argv):
    (tree / "pal.px").write_text(PAL.replace("@ramp lumen y Y", "@ramp lumen y Y\nl #ffffff\nu #eeeeee\nm #dddddd\n"
                                             "n #cccccc\ne #bbbbbb\nr #aaaaaa\nk #999999"))
    before = (tree / "tree.px").read_text()
    err = run(*argv)
    assert "is a ramp's name: write @" in err and (tree / "tree.px").read_text() == before


def test_check_strict_knows_ramp_lines(tree, capsys):
    assert run("check", "--strict", "tree.px", "pal.px") == 0


def test_palette_lists_ramps(tree, capsys):
    (tree / "tree.px").write_text(TREE.replace("q #203020\n", "q #203020\n# the moss\n@ramp moss q\n"))
    assert run("palette", "tree.px") == 0
    out = capsys.readouterr().out
    assert "ramps, dark to light:\n  bark: a b c  (shared)\n  lumen: y Y  (shared)\n  moss: q  # the moss\n" in out


def test_keep_lit_takes_a_ramp_and_the_recipe_reruns(tree, capsys):
    assert run("palette", "tree.px", "--variant", "night", "--derive-from", "base", "--darken", "0.5",
               "--keep-lit", "@lumen") == 0
    doc = pxart.parse(tree / "tree.px")
    night = doc.variants["night"]
    assert night["y"] == doc.resolved()["y"] and night["Y"] == doc.resolved()["Y"] and night["a"] != doc.resolved()["a"]
    assert "--keep-lit @lumen" in (tree / "tree.px").read_text()
    capsys.readouterr()
    assert run("palette", "tree.px") == 0
    out = capsys.readouterr().out
    assert "kept lit: y Y" in out and "not what its" not in out  # the line reads @lumen back


def test_keep_lit_mixes_a_ramp_and_keys(tree):
    assert run("palette", "tree.px", "--variant", "night", "--derive-from", "base", "--darken", "0.5",
               "--keep-lit", "@lumen,q") == 0
    doc = pxart.parse(tree / "tree.px")
    assert doc.variants["night"]["q"] == doc.resolved()["q"]


def test_lamplit_takes_a_ramp_with_a_strength_and_color(tree):
    assert pxart.lamplit_arg("@bark@0.42:#ff9040", pxart.parse(tree / "tree.px")) == (
        ["a", "b", "c"], 0.42, (255, 144, 64, 255))
    assert pxart.lamplit_arg("q,@bark", pxart.parse(tree / "tree.px"))[0] == ["q", "a", "b", "c"]
    assert run("palette", "tree.px", "--variant", "night", "--derive-from", "base", "--darken", "0.5",
               "--lamplit", "@bark@0.5") == 0
    assert "--lamplit @bark@0.5" in (tree / "tree.px").read_text()


def test_shade_ramp_takes_a_ramp(tree, capsys):
    (tree / "tree.px").write_text(TREE.replace("aabbcc\nyYqqyY\n", "bbbb\nbbbb\nbbbb\nbbbb\n"))
    assert run("shade", "tree.px", "--ramp", "@bark", "--light", "nw") == 0
    by_ramp = (tree / "tree.px").read_text()
    (tree / "tree.px").write_text(TREE.replace("aabbcc\nyYqqyY\n", "bbbb\nbbbb\nbbbb\nbbbb\n"))
    assert run("shade", "tree.px", "--ramp", "abc", "--light", "nw") == 0
    assert (tree / "tree.px").read_text() == by_ramp and "a" in by_ramp and "c" in by_ramp


def test_an_unknown_ramp_names_the_ones_there_are(tree):
    err = run("palette", "tree.px", "--variant", "night", "--derive-from", "base", "--keep-lit", "@lumne")
    assert "E_SELECT" in err and "no @ramp 'lumne'" in err and "(it has: bark, lumen)" in err and "'lumen'?" in err


def test_a_bad_ramp_reference(tree):
    assert "isn't a ramp name" in run("palette", "tree.px", "--variant", "night", "--derive-from", "base",
                                      "--keep-lit", "@1x")


def test_mask_keys_take_a_ramp(tree):
    assert run("mask", "tree.px", "--drop-keys", "@lumen") == 0
    assert "aabbcc\n..qq..\n" in (tree / "tree.px").read_text()


def test_remove_takes_a_key_out_of_the_files_ramps(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "m.px").write_text("pxart 1\nm #204020\nn #306030\no #50a050\n@ramp moss m n o\n@ramp tip o\n\nmn\n")
    assert run("palette", "m.px", "--remove", "o") == 0
    out = capsys.readouterr().out
    assert "@ramp moss now m n" in out and "@ramp tip removed" in out
    assert (tmp_path / "m.px").read_text() == "pxart 1\nm #204020\nn #306030\n@ramp moss m n\n\nmn\n"
    pxart.parse(tmp_path / "m.px")


def test_a_rename_follows_in_the_ramp(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "m.px").write_text("pxart 1\nm #204020\nn #306030\n@ramp moss m n\n\nmn\n")
    assert run("recolor", "m.px", "m>M") == 0
    assert "@ramp moss M n" in (tmp_path / "m.px").read_text()
    pxart.parse(tmp_path / "m.px")


def test_extract_to_and_repoint_carry_the_ramps(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "m.px").write_text("pxart 1\nm #204020\nn #306030\n@ramp moss m n\n\nmn\n")
    assert run("palette", "m.px", "--extract-to", "p.px", "--repoint") == 0
    assert "@ramp moss m n" in (tmp_path / "p.px").read_text()
    assert "@ramp" not in (tmp_path / "m.px").read_text()
    assert pxart.parse(tmp_path / "m.px").all_ramps() == {"moss": ["m", "n"]}


def test_extract_inline_palette_carries_imported_ramps_whole(tree):
    assert run("extract", "tree.px", "-o", "solo.px", "--inline-palette") == 0
    doc = pxart.parse(tree / "solo.px")
    assert doc.ramps == {"bark": ["a", "b", "c"], "lumen": ["y", "Y"]} and not doc.palette_refs


def test_a_ramp_needs_a_file():
    with pytest.raises(pxart.PxError, match="names a @ramp, which this option"):
        pxart.key_list("@bark", "--keep-lit")


def test_an_edit_keeps_each_ramp_line_where_it_was(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    text = ("pxart 1\na #000000\nb #111111\n@ramp ab a b\nc #222222\n. transparent\n@ramp abc a b c\nd #333333\n\n"
            "@variant night\na #000010\n\n@ramp dark a\n\nabcd\n")
    (tmp_path / "m.px").write_text(text)
    assert pxart.parse(tmp_path / "m.px").text() == text
    assert run("palette", "m.px", "--comment", "c", "mid") == 0
    assert (tmp_path / "m.px").read_text() == text.replace("c #222222", "# mid\nc #222222")
    assert run("palette", "m.px", "--remove", "d,b", "--to", "a") == 0
    assert (tmp_path / "m.px").read_text() == ("pxart 1\na #000000\n@ramp ab a\n# mid\nc #222222\n. transparent\n"
                                               "@ramp abc a c\n\n@variant night\na #000010\n\n@ramp dark a\n\naaca\n")


def test_removing_an_imported_key_trims_the_palette_files_ramps_too(tmp_path, monkeypatch, capsys):
    """PR #58 review 1: the palette file's own @ramp lines lose the key that goes, so it and its importers still
    parse."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pal.px").write_text("pxart 1\na #000000\nb #111111\nc #222222\n@ramp ab a b\n")
    (tmp_path / "s.px").write_text("pxart 1\n@palette pal.px\n@ramp mine c b\n\nac\n")
    assert run("palette", "s.px", "--remove", "b") == 0
    out = capsys.readouterr().out
    assert "@ramp ab now a in pal.px" in out and "@ramp mine now c" in out
    assert "@ramp ab a\n" in (tmp_path / "pal.px").read_text() and "@ramp mine c\n" in (tmp_path / "s.px").read_text()
    pxart.parse(tmp_path / "s.px")


def test_a_ramp_in_another_sprite_keeps_an_imported_key(tmp_path, monkeypatch, capsys):
    """PR #58 review 2: another sprite whose @ramp names the key uses it, so it stays in the palette file."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pal.px").write_text("pxart 1\na #000000\nb #111111\n")
    (tmp_path / "s.px").write_text("pxart 1\n@palette pal.px\n\nab\n")
    (tmp_path / "t.px").write_text("pxart 1\n@palette pal.px\n@ramp r a b\n\naa\n")
    assert run("palette", "s.px", "--remove", "b", "--to", "a") == 0
    assert "b stays in pal.px: t.px uses it" in capsys.readouterr().out
    pxart.parse(tmp_path / "t.px")


@pytest.mark.parametrize("argv", [["--remove", "@moss,o", "q"], ["--remove", "@moss", "o"]])
def test_the_remove_hint_keeps_a_ramp_whole(tmp_path, monkeypatch, capsys, argv):
    """PR #58 review 3: no traceback, and the hint's command names @moss as typed."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "f.px").write_text("pxart 1\nm #204020\nn #306030\no #50a050\nq #000000\n@ramp moss m n\n\nmnoq\n")
    with pytest.raises(SystemExit):
        pxart.main(["palette", "f.px", *argv])
    err = capsys.readouterr().err
    assert "Traceback" not in err and "--remove @moss," in err and "@mos," not in err


def test_inline_palette_keeps_a_local_ramp_after_its_key(tree):
    """PR #58 review 5: the imported keys go in above the file's own, and its @ramp line moves down with them."""
    (tree / "tree.px").write_text(TREE.replace("q #203020\n", "q #203020\n@ramp moss q\nr #102010\n"))
    assert run("extract", "tree.px", "-o", "solo.px", "--inline-palette") == 0
    text = (tree / "solo.px").read_text()
    assert "q #203020\n@ramp moss q\nr #102010\n" in text
