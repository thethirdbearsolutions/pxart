"""compose -o and crop -o into an existing OUT bring the @ramp lines of the keys they copy, with the ramp's other keys,
and --rekey gives a ramp's undrawn keys free ones when theirs are taken, for a new OUT too (PX-85)."""
import pathlib

import pytest

import pxart

CRATE = "pxart 1\nk #1b1420\nS #5a4028\ns #7a5838\nt #9a7848\n@ramp wood k S s t\n" \
        "@frame crate\nkkkk\nkSsk\nkstk\nkkkk\n"
CRYSTAL = "pxart 1\nS #304070\ns #5070b0\nt #80a0e0\nT #c0e0ff\n@ramp stone S s t T\n@frame gem\n.s.\nsss\n.s.\n"
EXIST = "pxart 1\nS #ff0000\na #00ff00\n@frame other\nSS\naa\n"


def run(*argv):
    try:
        pxart.main([str(a) for a in argv])
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 1
    return 0


@pytest.fixture
def art(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # relative paths, as the notes print them
    for name, text in (("crate.px", CRATE), ("crystal.px", CRYSTAL), ("exist.px", EXIST)):
        (tmp_path / name).write_text(text)
    return pathlib.Path(".")


def colors(doc, ks):
    return [doc.resolved()[k] for k in ks]


def test_crop_rekey_into_existing_out_brings_the_ramp(art, capsys):
    out = art / "exist.px"
    assert run("crop", art / "crate.px", "0,0,4,4", "-o", f"{out}:crate", "--rekey") == 0
    said = capsys.readouterr().out
    doc = pxart.parse(out)
    assert colors(doc, doc.ramps["wood"]) == colors(pxart.parse(art / "crate.px"), "kSst")
    assert doc.resolved()["S"] == (255, 0, 0, 255)  # OUT's own S is untouched
    assert "gains FILE (crate.px)'s @ramp wood" in said
    assert run("check", out) == 0
    assert run("shade", f"{out}:crate", "--ramp", "@wood", "--dry-run") == 0


def test_existing_out_gains_a_ramps_undrawn_keys(art, capsys):
    out = art / "exist.px"
    assert run("compose", f"{art / 'crystal.px'}@0,0", "--size", "3x3", "-o", f"{out}:gem", "--rekey") == 0
    said = capsys.readouterr().out
    doc = pxart.parse(out)
    stone = doc.ramps["stone"]
    assert len(stone) == 4 and colors(doc, stone) == colors(pxart.parse(art / "crystal.px"), "SstT")
    assert "crystal.px needs it (S: @ramp stone lists it)" in said
    assert run("check", out) == 0


def test_without_rekey_the_taken_key_is_left_out_with_a_note(art, capsys):
    out = art / "exist.px"
    assert run("compose", f"{art / 'crystal.px'}@0,0", "--size", "3x3", "-o", f"{out}:gem") == 0
    said = capsys.readouterr().out
    doc = pxart.parse(out)
    assert doc.ramps["stone"] == ["s", "t", "T"] and doc.resolved()["S"] == (255, 0, 0, 255)
    assert "@ramp stone (s t T), without S (exist.px has other colors for those letters; compose --rekey gives" in said
    assert run("check", out) == 0


def test_a_ramp_no_copied_key_is_in_stays_out(art, capsys):
    (art / "two.px").write_text(CRATE.replace("@ramp wood k S s t", "@ramp wood S s t\n@ramp ink k"))
    out = art / "exist.px"
    assert run("crop", art / "two.px", "0,0,1,1", "-o", f"{out}:corner") == 0  # draws only k
    doc = pxart.parse(out)
    assert doc.ramps == {"ink": ["k"]} and "t" not in doc.palette


def test_outs_own_ramp_of_that_name_stays_with_a_note(art, capsys):
    out = art / "exist.px"
    out.write_text(EXIST.replace("@frame", "@ramp wood S a\n@frame"))
    assert run("crop", art / "crate.px", "0,0,1,1", "-o", f"{out}:corner") == 0
    said = capsys.readouterr().out
    doc = pxart.parse(out)
    assert doc.ramps == {"wood": ["S", "a"]} and "t" not in doc.palette  # no undrawn keys for a ramp it can't take
    assert "@ramp wood is exist.px's (S a), so 'shade --ramp @wood' doesn't take" in said
    assert run("check", out) == 0


def test_new_out_rekey_moves_a_ramps_undrawn_keys(art, capsys):
    out = art / "mix.px"
    assert run("compose", "-o", out, f"{art / 'crate.px'}@0,0", f"{art / 'crystal.px'}@5,0", "--size", "8x4",
               "--rekey") == 0
    doc = pxart.parse(out)
    assert doc.ramps["wood"] == list("kSst")
    stone = doc.ramps["stone"]
    assert len(stone) == 4 and colors(doc, stone) == colors(pxart.parse(art / "crystal.px"), "SstT")
    assert run("shade", out, "--ramp", "@stone", "--dry-run") == 0


def test_new_out_without_rekey_warns_of_the_ramp_keys_it_loses(art, capsys):
    out = art / "mix.px"
    assert run("compose", "-o", out, f"{art / 'crate.px'}@0,0", f"{art / 'crystal.px'}@5,0", "--size", "8x4",
               "--rekey", "s") == 0
    said = capsys.readouterr().out
    assert "WARNING: mix.px leaves out layer 2 (crystal.px)'s colors for S t" in said
    assert "@ramp stone lists it" in said


def test_a_second_copy_into_out_finds_the_ramp_it_brought_before(art, capsys):
    """Loop finding: OUT already has the ramp from an earlier compose of the same file, so a second compose says
    nothing about it and moves no undrawn key."""
    out = art / "exist.px"
    assert run("compose", f"{art / 'crystal.px'}@0,0", "--size", "3x3", "-o", f"{out}:gem", "--rekey") == 0
    first = pxart.parse(out).ramps
    capsys.readouterr()
    assert run("compose", f"{art / 'crystal.px'}@0,0", "--size", "3x3", "-o", f"{out}:gem2", "--rekey") == 0
    said = capsys.readouterr().out
    assert pxart.parse(out).ramps == first
    assert "@ramp stone" not in said and "lists it" not in said


def test_review_transparent_key_stays_in_the_ramp(art, capsys):
    """PR #70 review 1: a ramp's transparent key comes along, as for a new OUT."""
    (art / "tr.px").write_text("pxart 1\nx transparent\ns #5070b0\nt #80a0e0\n@ramp fade x s t\n@frame g\ns.\nss\n")
    assert run("compose", "tr.px@0,0", "--size", "2x2", "-o", "exist.px:gem", "--rekey") == 0
    assert pxart.parse("exist.px").ramps["fade"] == ["x", "s", "t"]


def test_review_outs_imported_ramp_of_that_name_stays(art, capsys):
    """PR #70 review 2: a ramp OUT imports through @palette is OUT's, as its own lines are."""
    (art / "pal2.px").write_text("pxart 1\nq #ff0000\nr #00ff00\n@ramp stone q r\n")
    (art / "e.px").write_text("pxart 1\n@palette pal2.px\n@frame other\nqq\nrr\n")
    assert run("compose", "crystal.px@0,0", "--size", "3x3", "-o", "e.px:gem", "--rekey") == 0
    doc = pxart.parse("e.px")
    assert doc.all_ramps()["stone"] == ["q", "r"] and "stone" not in doc.ramps
    assert "@ramp stone is e.px's (q r)" in capsys.readouterr().out


def test_review_a_key_out_colors_otherwise_at_night_moves(art, capsys):
    """PR #70 review 3: an undrawn ramp key in OUT's base color but another variant color gets a key of its own."""
    (art / "crv.px").write_text(CRYSTAL.replace("@frame", "@variant night\nS #101020\ns #202040\nt #303060\n"
                                                         "T #404080\n@frame"))
    (art / "e.px").write_text("pxart 1\nT #c0e0ff\na #00ff00\n@variant night\nT #ff00ff\na #008000\n@frame o\nTa\n")
    assert run("compose", "crv.px@0,0", "--size", "3x3", "-o", "e.px:gem", "--rekey") == 0
    doc = pxart.parse("e.px")
    stone = doc.ramps["stone"]
    assert "T" not in stone and doc.resolved("night")[stone[-1]] == pxart.parse("crv.px").resolved("night")["T"]


def test_review_used_keys_only_brings_no_undrawn_keys(art, capsys):
    """PR #70 review 4."""
    assert run("compose", "crystal.px@0,0", "--size", "3x3", "-o", "exist.px:gem", "--used-keys-only") == 0
    doc = pxart.parse("exist.px")
    assert doc.ramps["stone"] == ["s"] and "T" not in doc.palette
    assert "--used-keys-only leaves out" in capsys.readouterr().out


def test_review_rekey_list_may_name_a_ramps_undrawn_key(art, capsys):
    """PR #70 review 5."""
    (art / "e.px").write_text("pxart 1\nS #ff0000\ns #00ff00\n@frame o\nSs\n")
    assert run("compose", "crystal.px@0,0", "--size", "3x3", "-o", "e.px:gem", "--rekey", "s,S") == 0
    doc = pxart.parse("e.px")
    assert colors(doc, doc.ramps["stone"]) == colors(pxart.parse("crystal.px"), "SstT")


def test_review_a_losing_ramps_undrawn_keys_stay_out(art, capsys):
    """PR #70 review 6: an earlier layer's ramp of that name wins; the later one's undrawn keys aren't copied."""
    (art / "rock.px").write_text("pxart 1\nX #555555\nY #777777\nZ #999999\n@ramp stone X Y Z\n@frame r\nX\n")
    assert run("compose", "crystal.px@0,0", "rock.px@4,0", "--size", "6x3", "-o", "exist.px:gem", "--rekey") == 0
    doc = pxart.parse("exist.px")
    assert "Y" not in doc.palette and "Z" not in doc.palette
    assert run("check", "--strict", "exist.px") in (0, 1) and "unused" not in capsys.readouterr().out
