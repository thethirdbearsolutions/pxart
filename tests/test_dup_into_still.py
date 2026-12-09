"""dup of an animation's frame (or group) into a @still group, or onto a top-level id, writes no @anim line for it,
as frames --copy-to doesn't; into another animation it still copies the @anim line (PX-86)."""
import pxart

HERO = """pxart 1
k #1b1420
@anim walk ms=120
@still icons
@frame walk/0
k.
.k
@frame walk/1
.k
k.
@frame icons/sword
kk
kk
"""


def run(*argv):
    try:
        pxart.main([str(a) for a in argv])
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 1
    return 0


def test_dup_frame_into_a_still_group_adds_no_anim_line(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    assert run("dup", f"{p}:walk/0", "icons/knight") == 0
    doc = pxart.parse(p)
    assert "icons" not in doc.anims and doc.stills == ["icons"]
    assert "@anim icons" not in p.read_text()
    assert run("check", p) == 0


def test_dup_group_into_a_still_group_adds_no_anim_line(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("@frame icons/sword\nkk\nkk\n", ""))
    assert run("dup", f"{p}:walk", "icons") == 0
    assert "@anim icons" not in p.read_text()
    assert [f.id for f in pxart.parse(p).frames if f.group == "icons"] == ["icons/0", "icons/1"]


def test_dup_onto_a_top_level_id_adds_no_anim_line(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    assert run("dup", f"{p}:walk/0", "portrait") == 0
    assert set(pxart.parse(p).anims) == {"walk"}


def test_dup_into_a_new_animation_still_copies_its_anim_line(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    assert run("dup", f"{p}:walk/0", "run/0") == 0
    assert pxart.parse(p).anims["run"]["ms"] == 120


def test_frames_copy_to_renamed_into_a_still_group_adds_no_anim_line(tmp_path, capsys):
    """Loop finding: frames --copy-to --rename into DST's @still group wrote an @anim line beside it too."""
    src, dst = tmp_path / "hero.px", tmp_path / "t.px"
    src.write_text(HERO)
    dst.write_text("pxart 1\nk #1b1420\n@still icons\n@frame icons/a\nk.\n.k\n")
    assert run("frames", f"{src}:walk", "--copy-to", dst, "--rename", "walk", "icons") == 0
    assert "@anim icons" not in dst.read_text() and "added @anim" not in capsys.readouterr().out
    assert run("check", dst) == 0


def test_dup_from_a_still_group_into_another_keeps_the_groups_pivot(tmp_path, capsys):
    """Review 1: a still group's @anim line can carry a pivot; with no @anim line for the copy's @still group, the
    copied frames carry it themselves."""
    p = tmp_path / "s.px"
    p.write_text("pxart 1\nk #1b1420\n@anim icons pivot=1,1\n@still icons\n@still props\n@frame icons/sword\nkk\nkk\n"
                 "@frame props/shield\nkk\nkk\n")
    assert run("dup", f"{p}:icons/sword", "props/sword") == 0
    doc = pxart.parse(p)
    assert doc.pivot(doc.get("props/sword")) == (1, 1) and "props" not in doc.anims
    p.write_text("pxart 1\nk #1b1420\n@anim icons pivot=1,1\n@still icons\n@still props\n@frame icons/sword\nkk\nkk\n"
                 "@frame props/shield\nkk\nkk\n")
    assert run("dup", f"{p}:icons", "props") == 0
    doc = pxart.parse(p)
    assert "props" not in doc.anims and doc.pivot(doc.get("props/sword")) == (1, 1)


def test_still_star_keeps_copying_the_anim_line(tmp_path, capsys):
    """Review 1: under '@still *' every group is a still, and dup copies the @anim line (its ms and pivot) as before."""
    p = tmp_path / "g.px"
    p.write_text("pxart 1\nk #1b1420\n@anim walk ms=120 pivot=0,1\n@still *\n@frame walk/0\nk.\n.k\n")
    assert run("dup", f"{p}:walk/0", "run/0") == 0
    assert pxart.parse(p).anims["run"]["pivot"] == (0, 1)
