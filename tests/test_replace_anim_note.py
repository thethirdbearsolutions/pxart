"""dup and flip/rotate -o FILE:GROUP with --replace onto an animation with its own @anim line say which of its
settings the copied group's @anim line replaced, and print the anim-set command that puts them back (PX-89).
--replace itself is unchanged: the same as removing the group, then copying."""
import re

import pxart

HERO = """pxart 1
k #1b1420
r #c0392b
@anim walk ms=120 pivot=1,1
@anim run ms=80 direction=pingpong pivot=0,0
@frame walk/0 ms=90
k.
.k
@frame walk/1
.k
k.
@frame run/0
rr
rr
"""


def run(*argv):
    try:
        pxart.main([str(a) for a in argv])
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 1
    return 0


def advice(out):
    m = re.search(r"to put (?:them|it) back: pxart (anim-set \S+ .*)$", out, re.M)
    assert m, out
    return m.group(1).split()


def test_dup_replace_names_the_replaced_settings_and_its_advice_restores_them(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    assert run("dup", f"{p}:walk", "run", "--replace") == 0
    out = capsys.readouterr().out
    assert "in place of its own ms=80 direction=pingpong pivot=0,0" in out
    assert pxart.parse(p).anims["run"]["ms"] == 120  # --replace still takes the source's line
    assert run(*advice(out)) == 0
    line = pxart.parse(p).anims["run"]
    assert (line["ms"], line["direction"], line["pivot"]) == (80, "pingpong", (0, 0))
    assert run("check", p) == 0


def test_flip_replace_says_so_too(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    assert run("flip", f"{p}:walk", "-o", f"{p}:run", "--replace") == 0
    assert advice(capsys.readouterr().out) == ["anim-set", f"{p}:run", "ms=80", "direction=pingpong", "pivot=0,0"]


def test_the_note_names_only_settings_the_group_had(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("@anim run ms=80 direction=pingpong pivot=0,0", "@anim run repeat=1"))
    assert run("rotate", f"{p}:walk", "180", "-o", f"{p}:run", "--replace") == 0
    assert advice(capsys.readouterr().out) == ["anim-set", f"{p}:run", "repeat=1"]


def test_no_note_when_nothing_of_its_own_changes(tmp_path, capsys):
    for line in ("@anim run ms=120 pivot=1,1\n", ""):
        p = tmp_path / "hero.px"
        p.write_text(HERO.replace("@anim run ms=80 direction=pingpong pivot=0,0\n", line))
        assert run("dup", f"{p}:walk", "run", "--replace") == 0
        assert "put" not in capsys.readouterr().out


def test_no_note_without_replace_or_onto_a_still_group(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("@anim run ms=80 direction=pingpong pivot=0,0", "@still run"))
    assert run("dup", f"{p}:walk", "run", "--replace") == 0
    assert "anim-set" not in capsys.readouterr().out
    p.write_text(HERO)
    assert run("dup", f"{p}:walk", "jog") == 0
    assert "anim-set" not in capsys.readouterr().out


def test_flip_notes_against_the_line_the_file_gets(tmp_path, capsys):
    """Loop finding: flip compared the group's own line with the source's line before the flip moved its pivot, so
    it noted a pivot the flip put back, and missed one the flip changed."""
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("@anim run ms=80 direction=pingpong pivot=0,0", "@anim run ms=120 pivot=0,1"))
    assert run("flip", f"{p}:walk", "-o", f"{p}:run", "--replace") == 0  # pivot 1,1 mirrors to 0,1: nothing lost
    assert "anim-set" not in capsys.readouterr().out
    p.write_text(HERO.replace("@anim run ms=80 direction=pingpong pivot=0,0", "@anim run ms=120 pivot=1,1"))
    assert run("flip", f"{p}:walk", "-o", f"{p}:run", "--replace") == 0  # its 1,1 becomes 0,1
    assert advice(capsys.readouterr().out) == ["anim-set", f"{p}:run", "pivot=1,1"]


def test_dry_run_says_would(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    assert run("dup", f"{p}:walk", "run", "--replace", "--dry-run") == 0
    assert "--replace would give run the copy's @anim line" in capsys.readouterr().out
    assert p.read_text() == HERO
