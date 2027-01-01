"""sheet --align pivot and export warn at an @anim line whose pivot a later @anim line for the group drops (PX-105)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pxart  # noqa: E402


def run(capsys, *argv):
    pxart.WARNED.clear()
    try:
        pxart.main([str(a) for a in argv])
        code = 0
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
    return code, capsys.readouterr().out


HERO = """pxart 1
k #000000
w #ffffff

@anim walk/right ms=120 pivot=1,1
@anim walk/right ms=90 direction=pingpong repeat=3

@frame walk/right/0
kw
wk

@frame walk/right/1
wk
kw
"""


def said(p):
    return (f"WARNING: {p}: line 5: @anim walk/right's pivot=1,1 isn't used: line 6's @anim walk/right replaces it, so "
            f"walk/right's frames have no pivot here (one line with every setting, the later value where lines "
            f"disagree: pxart anim-set {p}:walk/right direction=pingpong repeat=3 ms=90 pivot=1,1)")


def test_sheet_align_pivot_warns_and_the_advice_fixes_it(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    code, out = run(capsys, "sheet", p, "--align", "pivot", "-o", tmp_path / "s.png")
    assert code == 0 and said(p) in out
    code, out = run(capsys, *said(p).split("pxart ")[-1].rstrip(")").split())
    assert code == 0
    code, out = run(capsys, "sheet", p, "--align", "pivot", "-o", tmp_path / "s.png")
    assert code == 0 and "WARNING" not in out


def test_a_bottom_aligned_sheet_which_uses_no_pivot_says_nothing(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    code, out = run(capsys, "sheet", p, "-o", tmp_path / "s.png")
    assert code == 0 and "WARNING" not in out


def test_export_frames_and_aseprite_warn(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    code, out = run(capsys, "export", p, "--frames", tmp_path / "fr")
    assert code == 0 and said(p) in out
    code, out = run(capsys, "export", p, "--aseprite", tmp_path / "h.json")  # durations too: the whole line
    assert code == 0 and f"line 5: @anim walk/right's ms=120 pivot=1,1 isn't used" in out


def test_an_export_with_durations_warns_of_a_dropped_ms_alone(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("repeat=3\n", "repeat=3 pivot=1,1\n"))
    code, out = run(capsys, "export", p, "--tiled", tmp_path / "t.tsj")
    assert code == 0 and "line 5: @anim walk/right's ms=120 isn't used" in out


def test_a_frame_with_its_own_pivot_is_left_out_of_the_words(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("@frame walk/right/1", "@frame walk/right/1 pivot=0,1"))
    code, out = run(capsys, "sheet", p, "--align", "pivot", "-o", tmp_path / "s.png")
    assert "so walk/right's frames without a pivot of their own have no pivot here" in out


def test_anim_says_it_once(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    code, out = run(capsys, "anim", f"{p}:walk/right", "-o", tmp_path / "a.gif")
    assert code == 0 and out.count("line 5:") == 1


def test_the_same_pivot_on_both_lines_is_no_loss(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("repeat=3\n", "repeat=3 pivot=1,1\n"))
    code, out = run(capsys, "sheet", p, "--align", "pivot", "-o", tmp_path / "s.png")
    assert code == 0 and "WARNING" not in out


def test_every_frame_with_its_own_pivot_is_no_loss(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("@frame walk/right/0", "@frame walk/right/0 pivot=1,1")
                 .replace("@frame walk/right/1", "@frame walk/right/1 pivot=0,1"))
    for argv in (["sheet", p, "--align", "pivot", "-o", tmp_path / "s.png"], ["export", p, "--frames", tmp_path / "f"]):
        code, out = run(capsys, *argv)
        assert code == 0 and "line 5" not in out, argv


def test_tiled_warns_of_timing_not_of_a_pivot_it_doesnt_write(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO.replace("ms=120 pivot=1,1", "ms=90 pivot=1,1"))  # the lines differ only in the pivot
    code, out = run(capsys, "export", p, "--tiled", tmp_path / "t.tsj")
    assert code == 0 and "WARNING" not in out
    code, out = run(capsys, "export", p, "--indexed", tmp_path / "i.json")
    assert code == 0 and "line 5: @anim walk/right's pivot=1,1 isn't used" in out


def test_indexed_warns_of_the_ms_it_writes(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    code, out = run(capsys, "export", p, "--indexed", tmp_path / "i.json")
    assert code == 0 and "line 5: @anim walk/right's ms=120 pivot=1,1 isn't used" in out and "so this writes" in out


def test_onion_plain_sheet_and_paste_warn(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    for argv in (["onion", f"{p}:walk/right/0", f"{p}:walk/right/1", "-o", tmp_path / "o.png"],
                 ["sheet", p, "--plain", "--align", "pivot", "-o", tmp_path / "s.png"]):
        code, out = run(capsys, *argv)
        assert code == 0 and said(p) in out, argv
    dot = tmp_path / "dot.px"
    dot.write_text("pxart 1\nk #000000\n\n@frame dot\nk\n")
    code, out = run(capsys, "paste", dot, "--into", f"{p}:walk/right", "--at", "0,0", "--align", "pivot", "--dry-run")
    assert said(p) in out


def test_export_aseprite_with_frames_gives_the_fuller_timing_warning_once(tmp_path, capsys):
    p = tmp_path / "hero.px"
    p.write_text(HERO)
    code, out = run(capsys, "export", p, "--aseprite", tmp_path / "h.json", "--frames", tmp_path / "f")
    assert code == 0 and out.count("line 5:") == 1 and "ms=120 pivot=1,1 isn't used" in out
