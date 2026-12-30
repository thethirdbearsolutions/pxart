"""check notes a second @anim G / @still G / @variant NAME line, naming both lines and which wins (PX-99)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pxart  # noqa: E402


def check(capsys, *argv):
    try:
        pxart.main(["check", *map(str, argv)])
        code = 0
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
    return code, capsys.readouterr().out


DUP = "pxart 1\n. transparent\no #000000\n@anim walk ms=100\n@frame walk/0\no.\n@frame walk/1\n.o\n@anim walk ms=300\n"


def test_the_tickets_file_is_noted_and_strict_fails_it(tmp_path, capsys):
    p = tmp_path / "dup.px"
    p.write_text(DUP)
    code, out = check(capsys, p)
    assert code == 0
    assert (f"{p}: line 9: @anim walk repeats line 4's; pxart reads only the later one (ms=300), so line 4's ms=100 is "
            "dropped; remove line 4 (check --strict fails on it)") in out
    code, out = check(capsys, "--strict", p)
    assert code == 1
    assert f"FAIL {p}:9: E_DUP_SECTION: @anim walk repeats line 4's" in out
    assert f"ok   {p}" not in out and f"FAIL {p}: 2 frames" in out


def test_a_setting_only_the_earlier_line_has_gets_the_anim_set_that_keeps_it(tmp_path, capsys):
    p = tmp_path / "d.px"
    p.write_text(DUP.replace("@anim walk ms=100", "@anim walk direction=pingpong repeat=2"))
    code, out = check(capsys, p)
    assert "line 4's direction=pingpong repeat=2 are dropped: to keep them, pxart anim-set " in out
    fix = f"pxart anim-set {p}:walk direction=pingpong repeat=2"
    assert fix in out
    pxart.main(fix.split()[1:])
    capsys.readouterr()
    assert pxart.parse(p).anims["walk"] == {"direction": "pingpong", "repeat": 2, "ms": 300}
    code, out = check(capsys, "--strict", p)
    assert code == 0 and "E_DUP_SECTION" not in out and "repeats" not in out


def test_two_identical_anim_lines_say_to_remove_one(tmp_path, capsys):
    p = tmp_path / "s.px"
    p.write_text(DUP.replace("ms=300", "ms=100"))
    code, out = check(capsys, p)
    assert "line 9: @anim walk repeats line 4's; pxart reads only the later one (ms=100); remove line 4" in out
    assert "dropped" not in out


def test_two_night_blocks_setting_one_key_differently(tmp_path, capsys):
    p = tmp_path / "n.px"
    p.write_text("pxart 1\no #000000\nw #ffffff\n@variant night\no #111111\nw #222222\n\n"
                 "@variant night\no #333333\nw #222222\n\n@frame a\now\n")
    code, out = check(capsys, p)
    assert code == 0
    assert ("line 8: @variant night repeats line 4's; the two blocks are read as one night, and for 'o', set in both, "
            "line 8's block wins (o #333333 over #111111): put its key lines under one @variant night") in out
    assert "'w'" not in out  # the same color in both: nothing lost
    assert pxart.parse(p).variants["night"]["o"] == pxart.hex2rgba("#333333")
    code, out = check(capsys, "--strict", p)
    assert code == 1 and f"FAIL {p}:8: E_DUP_SECTION: @variant night repeats line 4's" in out


def test_night_blocks_with_no_key_in_common_still_say_they_read_as_one(tmp_path, capsys):
    p = tmp_path / "n.px"
    p.write_text("pxart 1\no #000000\nw #ffffff\n@variant night\no #111111\n\n@variant night\nw #222222\n\n"
                 "@frame a\now\n")
    code, out = check(capsys, p)
    assert "line 7: @variant night repeats line 4's; the two blocks are read as one night: put its key lines" in out


def test_a_palette_files_repeated_variant(tmp_path, capsys):
    p = tmp_path / "pal.px"
    p.write_text("pxart 1\no #000000\n@variant night\no #111111\n@variant night\no #222222\n")
    code, out = check(capsys, p)
    assert code == 0 and out.splitlines()[0] == f"ok   {p}: palette file, 1 key(s), variants night"
    assert f"{p}: line 5: @variant night repeats line 3's" in out and "(check --strict fails on it)" in out
    code, out = check(capsys, "--strict", p)
    assert code == 1 and f"FAIL {p}:5: E_DUP_SECTION" in out and f"ok   {p}" not in out


def test_a_repeated_still_line(tmp_path, capsys):
    p = tmp_path / "ui.px"
    p.write_text("pxart 1\no #000000\n@still ui\n@still ui\n@frame ui/0\no\n@frame ui/1\n.\n")
    code, out = check(capsys, p)
    assert "line 4: @still ui repeats line 3's; one is enough: remove line 4" in out


def test_different_groups_and_variants_are_not_repeats(tmp_path, capsys):
    p = tmp_path / "ok.px"
    p.write_text("pxart 1\no #000000\n@variant night\no #111111\n@variant dusk\no #222222\n"
                 "@anim walk ms=100\n@anim run ms=80\n@frame walk/0\no\n@frame run/0\no\n")
    code, out = check(capsys, "--strict", p)
    assert code == 0 and "repeats" not in out
