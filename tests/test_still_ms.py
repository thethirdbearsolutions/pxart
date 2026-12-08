"""An ms= on a frame in no animation (top-level, or in a @still group) is said (PX-83): nothing plays it, so check
and anim-set say so and print how to make it play."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pxart  # noqa: E402

MISC = "pxart 1\nk #000000\n\n@frame sign ms=250\nk\n@still ui\n@frame ui/key ms=500\nk\n@anim a\n@frame a/0 ms=90\nk\n"


def run(capsys, *args):
    try:
        code = pxart.main(list(args)) or 0
    except SystemExit as e:
        code = e.code
    return code, capsys.readouterr().out


def test_check_notes_each_idle_ms_with_its_fix(tmp_path, capsys):
    p = tmp_path / "m.px"
    p.write_text(MISC)
    code, out = run(capsys, "check", "--strict", str(p))
    assert code == 0  # a note, not a failure
    assert (f"frame sign has ms=250 but is in no animation, so nothing plays it (anim skips it; export marks it "
            f"still); to animate it, give it a group with its other frames: pxart frames {p} --rename sign sign/0"
            in out)
    assert f"frame ui/key has ms=500 but is in no animation" in out and f"pxart anim-set {p}:ui --no-still" in out
    assert "frame a/0" not in out  # played: its ms counts


def test_still_star_points_at_the_files_no_still(tmp_path, capsys):
    p = tmp_path / "m.px"
    p.write_text("pxart 1\nk #000000\n@still *\n\n@frame ui/a ms=100\nk\n")
    _, out = run(capsys, "check", str(p))
    assert f"take the @still off: pxart anim-set {p} --no-still" in out


def test_anim_set_ms_on_a_frame_or_still_group_says_so(tmp_path, capsys):
    p = tmp_path / "m.px"
    p.write_text(MISC)
    code, out = run(capsys, "anim-set", f"{p}:sign", "ms=400")
    assert code == 0 and "note: sign is in no animation, so nothing plays its ms; to animate it" in out
    code, out = run(capsys, "anim-set", f"{p}:ui/key", "ms=100")
    assert code == 0 and "note: ui/key is in no animation (@still ui), so nothing plays its ms" in out
    code, out = run(capsys, "anim-set", f"{p}:ui", "ms=100")
    assert code == 0 and "note: ui is @still, so nothing plays this timing" in out
    code, out = run(capsys, "anim-set", f"{p}:a/0", "ms=80")
    assert code == 0 and "nothing plays" not in out


def test_following_the_fix_clears_the_note(tmp_path, capsys):
    p = tmp_path / "m.px"
    p.write_text(MISC)
    run(capsys, "frames", str(p), "--rename", "sign", "sign/0")
    run(capsys, "anim-set", f"{p}:ui", "--no-still")
    _, out = run(capsys, "check", str(p))
    assert "in no animation" not in out


def test_two_top_level_frames_are_offered_one_group_and_a_slip_can_be_cleared(tmp_path, capsys):
    p = tmp_path / "n.px"
    p.write_text("pxart 1\nk #000000\n\n@frame sign ms=250\nk\n@frame sign_on ms=250\nk\n")
    _, out = run(capsys, "check", str(p))
    assert f"pxart frames {p} --rename sign sign-anim/0" in out and f"pxart frames {p} --rename sign_on sign-anim/1" in out
    assert f"if the ms is a slip: pxart anim-set {p}:sign_on ms=" in out
    run(capsys, "frames", str(p), "--rename", "sign_on", "sign-anim/1")  # either order works: the group is new
    run(capsys, "frames", str(p), "--rename", "sign", "sign-anim/0")
    _, out = run(capsys, "check", str(p))
    assert "in no animation" not in out  # the pair plays as sign


def test_still_star_and_a_group_line_both_come_off_and_the_anim_set_note_names_the_right_line(tmp_path, capsys):
    p = tmp_path / "s.px"
    p.write_text("pxart 1\nk #000000\n@still *\n@still ui\n\n@frame ui/key ms=500\nk\n@frame t/0\nk\n")
    _, out = run(capsys, "check", str(p))
    assert f"pxart anim-set {p} --no-still then pxart anim-set {p}:ui --no-still" in out
    _, out = run(capsys, "anim-set", f"{p}:t/0", "ms=90")
    assert "note: t/0 is in no animation (@still *)" in out


def test_timing_on_a_still_group_is_noted_by_check(tmp_path, capsys):
    p = tmp_path / "g.px"
    p.write_text("pxart 1\nk #000000\n@still ui\n@anim ui ms=150\n\n@frame ui/a\nk\n")
    _, out = run(capsys, "check", str(p))
    assert f"@anim ui sets timing, but @still ui keeps the group from playing; " in out


def test_an_unrelated_top_level_frame_gets_its_own_group(tmp_path, capsys):
    p = tmp_path / "q.px"
    p.write_text("pxart 1\nk #000000\n\n@frame sign ms=250\nk\n@frame sign_on ms=250\nk\n@frame tree ms=100\nk\n")
    _, out = run(capsys, "check", str(p))
    assert f"pxart frames {p} --rename tree tree/0;" in out


def test_a_frame_id_that_is_also_a_group_frees_it_first_and_lands_in_a_free_group(tmp_path, capsys):
    p = tmp_path / "c.px"
    p.write_text("pxart 1\nk #000000\n\n@frame sign ms=250\nk\n@frame sign/0\nk\n@frame sign/1\nk\n")
    _, out = run(capsys, "check", str(p))
    assert f"pxart frames {p} --rename sign/ sign-anim/ then pxart frames {p} --rename sign sign-anim2/0" in out
    run(capsys, "frames", str(p), "--rename", "sign/", "sign-anim/")
    run(capsys, "frames", str(p), "--rename", "sign", "sign-anim2/0")
    ids = [f.id for f in pxart.parse(p).frames]
    assert ids == ["sign-anim2/0", "sign-anim/0", "sign-anim/1"]


def test_a_pivot_on_a_still_group_is_no_timing_and_repeat_is(tmp_path, capsys):
    p = tmp_path / "g.px"
    p.write_text("pxart 1\nk #000000\n@still ui\n\n@frame ui/a\nk\n")
    code, out = run(capsys, "anim-set", f"{p}:ui", "pivot=0,0")
    assert code == 0 and "nothing plays" not in out
    run(capsys, "anim-set", f"{p}:ui", "repeat=2")
    _, out = run(capsys, "check", str(p))
    assert "@anim ui sets timing, but @still ui keeps the group from playing" in out
