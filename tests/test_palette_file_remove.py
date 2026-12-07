"""palette PAL --remove K [--to J] on a palette file that sprites import (PX-79): the sprites that take K from it are
refused (named, with the --to command) or, with --to J, repainted as J; never left broken."""
import pytest

import pxart

PAL = "pxart 1\nB #224422\nW #ffffff\nk #000000\n@variant night\nW #8888aa\n"
TREE = "pxart 1\n@palette village.px\n@frame tree\n.kk.\nkWBk\nkBWk\n.kk.\n"


def run(*argv):
    try:
        pxart.main([str(a) for a in argv])
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 1
    return 0


def run_err(*argv):
    with pytest.raises(SystemExit) as e:
        pxart.main([str(a) for a in argv])
    assert e.value.code != 0
    return str(e.value.code)


@pytest.fixture
def village(tmp_path):
    (tmp_path / "village.px").write_text(PAL)
    (tmp_path / "tree.px").write_text(TREE)
    return tmp_path


def test_refused_while_a_sprite_draws_the_key(village):
    pal, tree = village / "village.px", village / "tree.px"
    msg = run_err("palette", pal, "--remove", "W")
    assert "E_SELECT" in msg and "tree.px (W: 2 px)" in msg
    assert f"pxart palette {pal} --remove W --to K" in msg
    assert pal.read_text() == PAL and tree.read_text() == TREE


def test_to_repaints_the_importers_then_removes(village, capsys):
    pal, tree = village / "village.px", village / "tree.px"
    assert run("palette", pal, "--remove", "W", "--to", "B") == 0
    out = capsys.readouterr().out
    assert "removed W (and its line in @variant night)" in out and "tree.px: repainted 2 px of W as B" in out
    assert "W" not in pal.read_text()
    assert pxart.parse(tree).get("tree").grid == [".kk.", "kBBk", "kBBk", ".kk."]
    assert run("check", tree) == 0


def test_dry_run_writes_nothing(village, capsys):
    pal, tree = village / "village.px", village / "tree.px"
    assert run("palette", pal, "--remove", "W", "--to", "B", "--dry-run") == 0
    out = capsys.readouterr().out
    assert "+kBBk" in out and "would write" in out
    assert pal.read_text() == PAL and tree.read_text() == TREE


def test_a_sprite_with_its_own_key_line_is_left_alone(village, capsys):
    own = village / "own.px"
    own.write_text("pxart 1\n@palette village.px\nW #ff0000\n@frame a\nWW\n")
    (village / "tree.px").unlink()
    assert run("palette", village / "village.px", "--remove", "W") == 0
    assert own.read_text().endswith("@frame a\nWW\n")


def test_variant_line_in_an_importer_goes_with_to(village, capsys):
    lamp = village / "lamp.px"
    lamp.write_text("pxart 1\n@palette village.px\n@frame a\nkk\n@variant dusk\nW #445566\n")
    assert run("palette", village / "village.px", "--remove", "W", "--to", "B") == 0
    out = capsys.readouterr().out
    assert "lamp.px: dropped its line for W in @variant dusk" in out
    assert "W" not in lamp.read_text()
    assert run("check", lamp) == 0


def test_in_dir_reaches_sprites_elsewhere(tmp_path, capsys):
    (tmp_path / "pal").mkdir()
    (tmp_path / "art").mkdir()
    pal = tmp_path / "pal" / "village.px"
    pal.write_text(PAL)
    tree = tmp_path / "art" / "tree.px"
    tree.write_text(TREE.replace("@palette village.px", "@palette ../pal/village.px"))
    assert run("palette", pal, "--remove", "W") == 0  # pal/ alone: nobody there draws W
    pal.write_text(PAL)
    assert "art/tree.px (W: 2 px)" in run_err("palette", pal, "--remove", "W", "--in", tmp_path)
    assert run("palette", pal, "--remove", "W", "--to", "k", "--in", tmp_path) == 0
    assert pxart.parse(tree).get("tree").grid[1] == "kkBk"


def test_through_a_palette_file_chain(village, capsys):
    (village / "mid.px").write_text("pxart 1\n@palette village.px\nm #123456\n")
    (village / "tree.px").write_text(TREE.replace("village.px", "mid.px"))
    assert "tree.px (W: 2 px)" in run_err("palette", village / "village.px", "--remove", "W")


def test_o_out_leaves_the_importers_be(village, capsys):
    out = village / "new.px"
    assert run("palette", village / "village.px", "--remove", "W", "-o", out) == 0
    assert "W" not in out.read_text() and (village / "tree.px").read_text() == TREE
