"""An edit that moves @anim/@still lines says so (PX-25): pxart writes them as one block above the frames, so an @anim
line the author put beside its own group's frames moves up on the first edit of the file, and the note says which."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pxart  # noqa: E402

SPREAD = """pxart 1
k #000000

@anim b ms=100
@frame b/0
k
@frame b/1
k

@anim a ms=200
@frame a/0
k
@frame a/1
k

@still ui
@frame ui/0
k
"""


def run(capsys, *args):
    try:
        code = pxart.main(list(args)) or 0
    except SystemExit as e:
        code = e.code
    return code, capsys.readouterr().out


def test_an_edit_says_which_anim_lines_it_moved(tmp_path, capsys):
    p = tmp_path / "w.px"
    p.write_text(SPREAD)
    code, out = run(capsys, "palette", str(p), "--add", "q=#ffffff")
    assert code == 0
    assert out.splitlines()[0] == ("note: moved @anim a, @still ui in w.px above the frames, where pxart writes every "
                                   "@anim and @still line, in one block")
    assert "@anim b ms=100\n\n@anim a ms=200\n\n@still ui\n@frame b/0" in p.read_text()
    code, out = run(capsys, "anim-set", f"{p}:a", "ms=300")  # once moved, later edits say nothing
    assert code == 0 and "moved" not in out


def test_dry_run_says_would_move_and_a_file_already_in_one_block_gets_no_note(tmp_path, capsys):
    p = tmp_path / "w.px"
    p.write_text(SPREAD)
    code, out = run(capsys, "anim-set", f"{p}:a", "ms=300", "--dry-run")
    assert code == 0 and "note: would move @anim a, @still ui in w.px above the frames" in out and p.read_text() == SPREAD
    q = tmp_path / "q.px"
    q.write_text("pxart 1\nk #000000\n\n@anim b ms=100\n@anim a ms=200\n\n@frame b/0\nk\n@frame a/0\nk\n")
    code, out = run(capsys, "palette", str(q), "--add", "q=#ffffff")
    assert code == 0 and "moved" not in out


def test_an_edit_that_changes_nothing_leaves_the_spread_lines_and_one_that_writes_says_it_moved_them(tmp_path, capsys):
    p = tmp_path / "w.px"
    p.write_text(SPREAD)
    code, out = run(capsys, "palette", str(p), "--add", "k=#000000")  # the rewrite would be the move alone: it's
    assert code == 0 and "k is already #000000; unchanged; no change" in out  # no change, and the file stays (PX-103)
    assert "moved" not in out and p.read_text() == SPREAD
    code, out = run(capsys, "palette", str(p), "--add", "q=#ffffff")  # an edit that writes still says it moved them
    assert code == 0 and out.startswith("note: moved @anim a, @still ui in w.px above the frames")


def test_a_still_line_above_an_anim_line_that_swaps_is_said(tmp_path, capsys):
    p = tmp_path / "r.px"
    p.write_text("pxart 1\nk #000000\n\n@still ui\n@anim a ms=200\n\n@frame a/0\nk\n@frame ui/0\nk\n")
    code, out = run(capsys, "palette", str(p), "--add", "q=#ffffff")
    assert code == 0 and "note: moved @still ui, @anim a in r.px above the frames" in out


def test_o_into_a_new_file_says_it_too(tmp_path, capsys):
    p = tmp_path / "w.px"
    p.write_text(SPREAD)
    code, out = run(capsys, "flip", f"{p}:a/0", "-o", str(tmp_path / "new.px"))
    assert code == 0 and "note: moved @anim a, @still ui in new.px above the frames" in out and p.read_text() == SPREAD
