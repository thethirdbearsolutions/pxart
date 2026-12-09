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
