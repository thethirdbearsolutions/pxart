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
