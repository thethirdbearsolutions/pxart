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
    assert (f"{p}: line 9: @anim walk is on lines 4 and 9, and pxart reads only line 9's (ms=300), dropping line 4's "
            f"ms=100: to write one line with every setting, pxart anim-set {p}:walk ms=300 (where the lines disagree, "
            "on ms, that is line 9's value: give the one you meant) (check --strict fails on it)") in out
    code, out = check(capsys, "--strict", p)
    assert code == 1
    assert f"FAIL {p}:9: E_DUP_SECTION: @anim walk is on lines 4 and 9" in out
    assert f"ok   {p}" not in out and f"FAIL {p}: 2 frames" in out


def test_a_setting_only_the_earlier_line_has_gets_the_anim_set_that_keeps_it(tmp_path, capsys):
    p = tmp_path / "d.px"
    p.write_text(DUP.replace("@anim walk ms=100", "@anim walk direction=pingpong repeat=2"))
    code, out = check(capsys, p)
    assert "dropping line 4's direction=pingpong repeat=2: to write one line with every setting" in out
    fix = f"pxart anim-set {p}:walk direction=pingpong repeat=2 ms=300"
    assert fix + " (check --strict" in out  # nothing disagrees
    pxart.main(fix.split()[1:])
    capsys.readouterr()
    assert pxart.parse(p).anims["walk"] == {"direction": "pingpong", "repeat": 2, "ms": 300}
    code, out = check(capsys, "--strict", p)
    assert code == 0 and "E_DUP_SECTION" not in out and "repeats" not in out


def test_two_identical_anim_lines_say_to_remove_one(tmp_path, capsys):
    p = tmp_path / "s.px"
    p.write_text(DUP.replace("ms=300", "ms=100"))
    code, out = check(capsys, p)
    assert "line 9: @anim walk is on lines 4 and 9, the same each time; one is enough: remove line 4" in out
    assert "dropping" not in out


def test_two_night_blocks_setting_one_key_differently(tmp_path, capsys):
    p = tmp_path / "n.px"
    p.write_text("pxart 1\no #000000\nw #ffffff\n@variant night\no #111111\nw #222222\n\n"
                 "@variant night\no #333333\nw #222222\n\n@frame a\now\n")
    code, out = check(capsys, p)
    assert code == 0
    assert ("line 8: @variant night is on lines 4 and 8, and pxart reads their key lines as one night: put them under "
            "one @variant night") in out
    assert "line 9: @variant night sets 'o' on lines 5 and 9, and line 9's #333333 wins over #111111" in out
    assert "'w'" not in out  # the same color in both: nothing lost
    assert pxart.parse(p).variants["night"]["o"] == pxart.hex2rgba("#333333")
    code, out = check(capsys, "--strict", p)
    assert code == 1 and f"FAIL {p}:8: E_DUP_SECTION: @variant night is on lines 4 and 8" in out


def test_night_blocks_with_no_key_in_common_still_say_they_read_as_one(tmp_path, capsys):
    p = tmp_path / "n.px"
    p.write_text("pxart 1\no #000000\nw #ffffff\n@variant night\no #111111\n\n@variant night\nw #222222\n\n"
                 "@frame a\now\n")
    code, out = check(capsys, p)
    assert "line 7: @variant night is on lines 4 and 7, and pxart reads their key lines as one night" in out
    assert "sets" not in out


def test_a_palette_files_repeated_variant(tmp_path, capsys):
    p = tmp_path / "pal.px"
    p.write_text("pxart 1\no #000000\n@variant night\no #111111\n@variant night\no #222222\n")
    code, out = check(capsys, p)
    assert code == 0 and out.splitlines()[0] == f"ok   {p}: palette file, 1 key(s), variants night"
    assert f"{p}: line 5: @variant night is on lines 3 and 5" in out and "(check --strict fails on it)" in out
    code, out = check(capsys, "--strict", p)
    assert code == 1 and f"FAIL {p}:5: E_DUP_SECTION" in out and f"ok   {p}" not in out


def test_a_repeated_still_line(tmp_path, capsys):
    p = tmp_path / "ui.px"
    p.write_text("pxart 1\no #000000\n@still ui\n@still ui\n@frame ui/0\no\n@frame ui/1\n.\n")
    code, out = check(capsys, p)
    assert "line 4: @still ui is on lines 3 and 4; one is enough: remove line 3" in out


def test_different_groups_and_variants_are_not_repeats(tmp_path, capsys):
    p = tmp_path / "ok.px"
    p.write_text("pxart 1\no #000000\n@variant night\no #111111\n@variant dusk\no #222222\n"
                 "@anim walk ms=100\n@anim run ms=80\n@frame walk/0\no\n@frame run/0\no\n")
    code, out = check(capsys, "--strict", p)
    assert code == 0 and "repeats" not in out


def test_three_anim_lines_make_one_note_naming_every_line_and_the_fix_merges_them(tmp_path, capsys):
    p = tmp_path / "torch.px"
    p.write_text("pxart 1\no #000000\n@anim burn ms=120\n@anim burn direction=pingpong\n@anim burn ms=80 pivot=0,0\n"
                 "@frame burn/0\no\n@frame burn/1\n.\n")
    code, out = check(capsys, p)
    notes = [l for l in out.splitlines() if "@anim burn" in l]
    assert len(notes) == 1
    assert ("line 5: @anim burn is on lines 3, 4 and 5, and pxart reads only line 5's (ms=80 pivot=0,0), dropping line "
            "3's ms=120; line 4's direction=pingpong") in notes[0]
    pxart.main(["anim-set", f"{p}:burn", "direction=pingpong", "ms=80", "pivot=0,0"])
    capsys.readouterr()
    assert p.read_text().count("@anim burn") == 1
    assert check(capsys, "--strict", p)[0] == 0


def test_a_key_set_twice_in_one_variant_block(tmp_path, capsys):
    p = tmp_path / "k.px"
    p.write_text("pxart 1\no #000000\n@variant night\no #111111\no #222222\n\n@frame a\no\n")
    code, out = check(capsys, p)
    assert "line 5: @variant night sets 'o' on lines 4 and 5, and line 5's #222222 wins over #111111" in out
    assert "is on lines" not in out
    assert check(capsys, "--strict", p)[0] == 1


def test_a_palette_files_repeated_anim_says_remove_not_an_anim_set_that_would_fail(tmp_path, capsys):
    p = tmp_path / "pa.px"
    p.write_text("pxart 1\no #000000\n@variant night\no #111111\n@anim o ms=1\n@anim o ms=2\n@variant night\n"
                 "o #222222\n")
    code, out = check(capsys, p)
    assert "anim-set" not in out
    assert "line 6: @anim o is on lines 5 and 6, and pxart reads only line 6's (ms=2); a palette file has no frames" in out
    lines = [int(l.split("line ")[1].split(":")[0]) for l in out.splitlines()[1:]]
    assert lines == sorted(lines)  # notes in line order


def test_a_later_line_that_adds_settings_isnt_called_the_same(tmp_path, capsys):
    p = tmp_path / "s.px"
    p.write_text(DUP.replace("@anim walk ms=100", "@anim walk"))
    code, out = check(capsys, p)
    assert ("line 9: @anim walk is on lines 4 and 9, and line 9's, which pxart reads, sets all that line 4 sets; one is "
            "enough: remove line 4") in out
    assert "same each time" not in out


def test_a_selector_says_nothing_of_another_groups_repeat(tmp_path, capsys):
    p = tmp_path / "w.px"
    p.write_text("pxart 1\no #000000\n@anim walk ms=1\n@anim walk ms=2\n@frame walk/0\no\n@frame run/0\no\n")
    assert check(capsys, "--strict", f"{p}:run")[0] == 0
    code, out = check(capsys, "--strict", f"{p}:walk")
    assert code == 1 and "E_DUP_SECTION: @anim walk" in out


def test_a_repeated_variant_base_is_left_to_its_bad_id(tmp_path, capsys):
    p = tmp_path / "b.px"
    p.write_text("pxart 1\no #000000\n@variant base\no #111111\n@variant base\no #222222\n@frame a\no\n")
    code, out = check(capsys, p)
    assert code == 1 and "E_BAD_ID" in out and "E_DUP_SECTION" not in out and "wins" not in out


def test_crlf_line_numbers(tmp_path, capsys):
    p = tmp_path / "c.px"
    p.write_bytes(DUP.replace("\n", "\r\n").encode())
    code, out = check(capsys, p)
    assert "line 9: @anim walk is on lines 4 and 9" in out
