"""A new OUT from compose -o or crop -o carries its layers' @ramp lines (PX-80), so 'shade OUT --ramp @NAME' works
as it did on the layer: --rekey's moves are followed, a name two layers give different keys keeps the first with a
note, and imported ramps come along as lines when OUT can't import the layers' @palette files."""
import pytest

import pxart

TREE = "pxart 1\nk #1b1420\nb #3a2a1a\nB #5a4028\nL #7a5838\ng #2f6b2f\n@ramp bark b B L\n" \
       "@frame tree\n.gg.\ngggg\n.bB.\n.BL.\n"
ROCK = "pxart 1\ns #555555\nS #888888\n@ramp stone s S\n@frame rock\nsS\nSs\n"
LOG = "pxart 1\nb #6a4a2a\nB #8a6a3a\n@ramp bark b B\n@frame log\nbB\nBb\n"


def run(*argv):
    try:
        pxart.main([str(a) for a in argv])
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 1
    return 0


@pytest.fixture
def art(tmp_path):
    for name, text in (("tree.px", TREE), ("rock.px", ROCK), ("log.px", LOG)):
        (tmp_path / name).write_text(text)
    return tmp_path


def test_compose_carries_each_layers_ramps(art, capsys):
    out = art / "scene.px"
    assert run("compose", f"{art / 'tree.px'}@0,0", f"{art / 'rock.px'}@4,2", "--size", "6x4", "-o", out) == 0
    assert pxart.parse(out).ramps == {"bark": ["b", "B", "L"], "stone": ["s", "S"]}
    assert run("shade", out, "--ramp", "@bark", "--dry-run") == 0
    assert run("check", out) == 0


def test_crop_carries_the_ramps(art, capsys):
    out = art / "cut.px"
    assert run("crop", art / "tree.px", "0,0,4,4", "-o", out) == 0
    assert pxart.parse(out).ramps == {"bark": ["b", "B", "L"]}
    assert run("shade", out, "--ramp", "@bark", "--dry-run") == 0


def test_rekey_moves_and_a_clashing_name_keeps_the_first(art, capsys):
    out = art / "s.px"
    assert run("compose", f"{art / 'tree.px'}@0,0", f"{art / 'log.px'}@4,2", "--size", "6x4", "-o", out,
               "--rekey") == 0
    said = capsys.readouterr().out
    assert pxart.parse(out).ramps == {"bark": ["b", "B", "L"]}
    assert "@ramp bark is layer 1 (" in said and "tree.px)'s (b B L), so 'shade --ramp @bark' doesn't take" in said
    assert "log.px)'s, c a in OUT; a line '@ramp NAME c a'" in said
    assert run("check", out) == 0
    assert run("shade", out, "--ramp", "@bark", "--dry-run") == 0


def test_rekeyed_ramp_follows_the_move(art, capsys):
    (art / "log.px").write_text(LOG.replace("@ramp bark", "@ramp wood"))
    out = art / "s.px"
    assert run("compose", f"{art / 'tree.px'}@0,0", f"{art / 'log.px'}@4,2", "--size", "6x4", "-o", out,
               "--rekey") == 0
    doc = pxart.parse(out)
    assert doc.ramps["wood"] == ["c", "a"] and [doc.palette[k] for k in "ca"] == [
        pxart.parse(art / "log.px").palette[k] for k in "bB"]


def test_imported_ramp_comes_as_a_line_when_out_cannot_import(art, capsys):
    (art / "pal.px").write_text("pxart 1\nm #224422\nM #448844\n@ramp moss m M\n")
    (art / "mossy.px").write_text("pxart 1\n@palette pal.px\n@frame a\nmM\n")
    out = art / "s.px"
    assert run("compose", f"{art / 'mossy.px'}@0,0", f"{art / 'rock.px'}@2,0", "--size", "4x2", "-o", out) == 0
    doc = pxart.parse(out)
    assert doc.palette_refs == [] and doc.ramps == {"moss": ["m", "M"], "stone": ["s", "S"]}


def test_shared_import_keeps_the_ramp_imported(art, capsys):
    (art / "pal.px").write_text("pxart 1\nm #224422\nM #448844\n@ramp moss m M\n")
    (art / "mossy.px").write_text("pxart 1\n@palette pal.px\n@frame a\nmM\n")
    out = art / "s.px"
    assert run("compose", f"{art / 'mossy.px'}@0,0", "--size", "2x1", "-o", out) == 0
    doc = pxart.parse(out)
    assert doc.palette_refs == ["pal.px"] and doc.ramps == {} and doc.all_ramps() == {"moss": ["m", "M"]}


def test_used_keys_only_trims_a_ramp_with_a_note(art, capsys):
    out = art / "cut.px"
    assert run("crop", art / "tree.px", "1,2,1,1", "-o", out, "--used-keys-only") == 0
    said = capsys.readouterr().out
    assert pxart.parse(out).ramps == {"bark": ["b"]}
    assert "@ramp bark now b (--used-keys-only" in said


def test_rekey_moves_an_imported_ramps_keys_too(art, capsys):
    """A ramp a layer imports through @palette follows --rekey's moves, as its own ramps do (loop finding)."""
    (art / "pal.px").write_text("pxart 1\ns #6a6a90\nS #9a9ac0\n@ramp gem s S\n")
    (art / "gem.px").write_text("pxart 1\n@palette pal.px\n@frame a\nsS\nSs\n")
    out = art / "s.px"
    assert run("compose", f"{art / 'rock.px'}@0,0", f"{art / 'gem.px'}@2,0", "--size", "4x2", "-o", out,
               "--rekey") == 0
    doc = pxart.parse(out)
    gem = doc.ramps["gem"]
    assert len(gem) == 2 and "s" not in gem and "S" not in gem
    assert [doc.palette[k] for k in gem] == [pxart.parse(art / "gem.px").resolved()[k] for k in "sS"]
    assert run("shade", out, "--ramp", "@gem", "--dry-run") == 0


def test_a_layers_own_ramp_wins_over_the_shared_import(art, capsys):
    """A layer's own @ramp over an imported one of the same name wins in OUT as it did in the layer (review 1)."""
    (art / "pal.px").write_text("pxart 1\nm #224422\nM #448844\nn #112211\n@ramp moss m M\n")
    (art / "mossy.px").write_text("pxart 1\n@palette pal.px\n@ramp moss n m M\n@frame a\nnmM\n")
    out = art / "s.px"
    assert run("compose", f"{art / 'mossy.px'}@0,0", "--size", "3x1", "-o", out) == 0
    doc = pxart.parse(out)
    assert doc.palette_refs == ["pal.px"] and doc.all_ramps()["moss"] == ["n", "m", "M"]


def test_the_comment_above_a_ramp_comes_along(art, capsys):
    """Comments on @ramp lines come along, as on key lines (review 2)."""
    (art / "tree.px").write_text(TREE.replace("@ramp bark", "# trunk, dark to light\n@ramp bark"))
    out = art / "cut.px"
    assert run("crop", art / "tree.px", "0,0,4,4", "-o", out) == 0
    assert "# trunk, dark to light\n@ramp bark b B L" in out.read_text()


def test_compose_used_keys_only_says_why(art, capsys):
    """compose --used-keys-only trims a ramp and says it was --used-keys-only (review 3)."""
    out = art / "s.px"
    assert run("compose", f"{art / 'tree.px'}@0,0", "--size", "4x4", "-o", out, "--used-keys-only") == 0
    said = capsys.readouterr().out
    assert pxart.parse(out).ramps == {"bark": ["b", "B", "L"]}
    (art / "t2.px").write_text(TREE.replace(".BL.", ".BB."))
    out2 = art / "s2.px"
    assert run("compose", f"{art / 't2.px'}@0,0", "--size", "4x4", "-o", out2, "--used-keys-only") == 0
    said = capsys.readouterr().out
    assert pxart.parse(out2).ramps == {"bark": ["b", "B"]}
    assert "keeps b B, not L (--used-keys-only leaves out the keys the canvas doesn't draw)" in said
