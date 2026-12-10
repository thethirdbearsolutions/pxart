"""dup and flip/rotate -o FILE:GROUP with --replace onto a @still group keep its @still line: the copies land as
stills, with the stills note and no @anim line, as a copy into that group without --replace does (PX-88)."""
import pxart

HERO = """pxart 1
k #1b1420
r #c0392b
@anim walk ms=120 pivot=1,1
@still icons
@frame walk/0 ms=90
k.
.k
@frame walk/1
.k
k.
@frame icons/sword
rr
rr
"""


def run(*argv):
    try:
        pxart.main([str(a) for a in argv])
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 1
    return 0


def lands_as_stills(p, ids, pivot=(1, 1)):
    doc = pxart.parse(p)
    assert "icons" not in doc.anims and "@anim icons" not in p.read_text()
    assert doc.stills == ["icons"]
    assert [f.id for f in doc.frames if f.group == "icons"] == ids
    for i in ids:  # no timing, and the walk's pivot carried on the frame itself
        assert doc.get(i).ms is None and doc.pivot(doc.get(i)) == pivot
    assert run("check", p) == 0


def test_dup_group_replace_onto_a_still_group_keeps_it_still(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    assert run("dup", f"{p}:walk", "icons", "--replace") == 0
    out = capsys.readouterr().out
    assert "as stills (@still icons)" in out and "added @anim" not in out and "removed @still" not in out
    lands_as_stills(p, ["icons/0", "icons/1"])


def test_flip_replace_onto_a_still_group_keeps_it_still(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    assert run("flip", f"{p}:walk", "-o", f"{p}:icons", "--replace") == 0
    assert "as stills" in capsys.readouterr().out
    lands_as_stills(p, ["icons/0", "icons/1"], pivot=(0, 1))  # mirrored across the 2px width
    assert pxart.parse(p).get("icons/0").grid == [".k", "k."]  # flipped


def test_rotate_replace_onto_a_still_group_keeps_it_still(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("pivot=1,1", "pivot=0,0"))
    assert run("rotate", f"{p}:walk", "180", "-o", f"{p}:icons", "--replace") == 0
    assert "as stills (@still icons)" in capsys.readouterr().out
    lands_as_stills(p, ["icons/0", "icons/1"], pivot=(1, 1))  # turned with the pixels


def test_rotate_replace_notes_the_turned_pivot(tmp_path, capsys):
    """Review 3: the note rotate prints once the pivots have turned."""
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("pivot=1,1", "pivot=0,0"))
    assert run("rotate", f"{p}:walk", "180", "-o", f"{p}:icons", "--replace") == 0
    out = capsys.readouterr().out
    assert "icons/0, icons/1 land in" in out and "; pivot 1,1 kept" in out


def test_transpose_replace_onto_a_still_group_keeps_it_still(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("pivot=1,1", "pivot=1,0"))
    assert run("transpose", f"{p}:walk", "-o", f"{p}:icons", "--replace") == 0
    lands_as_stills(p, ["icons/0", "icons/1"], pivot=(0, 1))


def test_dup_frame_replace_onto_a_top_level_id_lands_as_a_still(tmp_path, capsys):
    """Review 1: a top-level frame is a still too, so a one-frame --replace onto one lands as dup without --replace
    lands there."""
    p = tmp_path / "hero.px"
    p.write_text(HERO + "@frame sword\nrr\nrr\n")
    assert run("dup", f"{p}:walk/0", "sword", "--replace") == 0
    out = capsys.readouterr().out
    assert "sword lands in" in out and "(a top-level id)" in out
    doc = pxart.parse(p)
    assert doc.get("sword").ms is None and doc.get("sword").pivot == (1, 1)


def test_the_stills_note_names_each_pivot_when_they_differ(tmp_path, capsys):
    """Review 2: one pivot is named once only when every copy has it; otherwise each copy's, in order."""
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("@frame walk/1\n", "@frame walk/1 pivot=0,0\n"))
    assert run("dup", f"{p}:walk", "icons", "--replace") == 0
    assert "; pivots 1,1 0,0 kept" in capsys.readouterr().out


def test_dup_frame_replace_into_a_still_group_lands_as_a_still(tmp_path, capsys):
    """The one-frame form too: dup FILE:walk/0 icons/sword --replace dropped the walk's pivot and kept ms=90."""
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    assert run("dup", f"{p}:walk/0", "icons/sword", "--replace") == 0
    assert "icons/sword lands in" in capsys.readouterr().out
    lands_as_stills(p, ["icons/sword"])


def test_replace_onto_an_animation_still_takes_the_sources_anim_line(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("@still icons\n", "@anim icons ms=300\n"))
    assert run("dup", f"{p}:walk", "icons", "--replace") == 0
    doc = pxart.parse(p)
    assert doc.anims["icons"]["ms"] == 120 and doc.stills == []


def test_replace_whose_copies_land_in_a_subgroup_drops_the_emptied_still_line(tmp_path, capsys):
    """@still icons with no frame left directly under it once the copies land in icons/down: the line goes, as
    before (a group's @still line marks that group, not the groups under it)."""
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("walk/0", "walk/down/0").replace("walk/1", "walk/down/1")
                 .replace("@anim walk ", "@anim walk/down "))
    assert run("dup", f"{p}:walk", "icons", "--replace") == 0
    doc = pxart.parse(p)
    assert doc.stills == [] and "icons/down" in doc.anims


def test_the_stills_note_names_the_pivot_the_copies_end_with(tmp_path, capsys):
    """Loop finding: after flip or transpose the note named the walk's pivot, not the moved one the file has; and one
    pivot shared by every copy is named once."""
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    assert run("flip", f"{p}:walk", "-o", f"{p}:icons", "--replace") == 0
    assert "; pivot 0,1 kept" in capsys.readouterr().out
    p.write_text(HERO.replace("pivot=1,1", "pivot=1,0"))
    assert run("transpose", f"{p}:walk", "-o", f"{p}:icons", "--replace") == 0
    out = capsys.readouterr().out
    assert "; pivot 0,1 kept" in out and pxart.parse(p).get("icons/0").pivot == (0, 1)
