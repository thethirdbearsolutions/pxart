"""dup and flip/rotate -o FILE:GROUP with --replace onto an animation with its own @anim line say which of its
settings the copied group's @anim line replaced, and print the anim-set command that puts them back (PX-89).
--replace itself is unchanged: the same as removing the group, then copying."""
import re
import shlex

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
    m = re.search(r"to put its @anim line back as it was: pxart (anim-set .*)$", out, re.M)
    assert m, out
    return shlex.split(m.group(1))


def test_dup_replace_names_the_replaced_settings_and_its_advice_restores_them(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    assert run("dup", f"{p}:walk", "run", "--replace") == 0
    out = capsys.readouterr().out
    assert "replaced run's own @anim settings (ms=80 direction=pingpong pivot=0,0) with the copy's" in out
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
    assert advice(capsys.readouterr().out) == ["anim-set", f"{p}:run", "ms=", "repeat=1", "pivot="]  # exactly as it was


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
    assert "--replace would replace run's own @anim settings" in capsys.readouterr().out
    assert p.read_text() == HERO


def test_settings_the_copy_adds_are_cleared_by_the_advice(tmp_path, capsys):
    """Review 2: walk's direction and repeat come along; putting run's line back clears them."""
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("@anim walk ms=120 pivot=1,1", "@anim walk ms=120 direction=pingpong repeat=2")
                 .replace("@anim run ms=80 direction=pingpong pivot=0,0", "@anim run ms=80"))
    assert run("dup", f"{p}:walk", "run", "--replace") == 0
    assert run(*advice(capsys.readouterr().out)) == 0
    assert {k: v for k, v in pxart.parse(p).anims["run"].items() if v is not None} == {"ms": 80}


def test_the_source_with_no_anim_line_says_removed(tmp_path, capsys):
    """Review 1: with no @anim walk, run is left with no line at all, and the note says so."""
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("@anim walk ms=120 pivot=1,1\n", ""))
    assert run("dup", f"{p}:walk", "run", "--replace") == 0
    out = capsys.readouterr().out
    assert "removed run's own @anim settings (ms=80 direction=pingpong pivot=0,0);" in out
    assert run(*advice(out)) == 0 and pxart.parse(p).anims["run"]["direction"] == "pingpong"


def test_a_path_with_a_space_is_quoted(tmp_path, capsys):
    """Review 3: the printed command runs as printed."""
    d = tmp_path / "my art"
    d.mkdir()
    p = d / "hero.px"
    p.write_text(HERO)
    assert run("flip", f"{p}:walk", "-o", f"{p}:run", "--replace") == 0
    out = capsys.readouterr().out
    assert f"'{p}:run'" in out and run(*advice(out)) == 0
    assert pxart.parse(p).anims["run"]["ms"] == 80


def test_a_group_left_with_no_frames_of_its_own_says_so_without_a_command(tmp_path, capsys):
    """Review 4: the copies land in run/x, under run, so run's own line goes and can't time anything."""
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("walk/0", "walk/x/0").replace("walk/1", "walk/x/1").replace("@anim walk ", "@anim walk/x "))
    assert run("dup", f"{p}:walk", "run", "--replace") == 0
    out = capsys.readouterr().out
    assert "removed run's own @anim line (ms=80 direction=pingpong pivot=0,0): no frame is left directly in run" in out
    assert "anim-set those groups" in out and "pxart anim-set" not in out
