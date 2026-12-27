"""check --strict: a file whose note --strict turns into a failure gets FAIL on its own line, never ok (PX-91). The walk is
the PX-3 loop's: walk/1 and walk/2 are the same frame."""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pxart  # noqa: E402

WALK_DUP = """pxart 1
k #000000
g #33aa33
@anim walk ms=100

@frame walk/0
.k.
kgk
k.k
@frame walk/1
.k.
kgk
.k.
@frame walk/2
.k.
kgk
.k.
@frame walk/3
.k.
kgk
kk.
"""
ORPHAN = "k #000000\n@anim gone ms=5\n@frame a/0\nk\n"
CLEAN = WALK_DUP.replace("@frame walk/2\n.k.\nkgk\n.k.", "@frame walk/2\n.k.\nkgk\nk..")


def check(capsys, *argv):
    try:
        pxart.main(["check", *argv])
        code = 0
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
    return code, capsys.readouterr().out


def verdicts(out, name):
    """The verdicts on lines about the file itself (not FILE:FRAME), FAIL or ok, in order."""
    return [l[:4].strip() for l in out.splitlines()
            if l[:4] in ("FAIL", "ok  ") and l[5:].split(":")[0] == name]


@pytest.fixture
def files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "walk_dup.px").write_text(WALK_DUP)
    (tmp_path / "orph.px").write_text(ORPHAN)
    (tmp_path / "clean.px").write_text(CLEAN)
    return tmp_path


@pytest.mark.parametrize("name", ["walk_dup.px", "orph.px"])  # E_SAME_FRAMES; E_SELECT on a one-frame file
@pytest.mark.parametrize("extra", [[], ["-v"], ["--size", "4x4"], ["-v", "--size", "4x4"]])
def test_a_file_strict_fails_is_never_ok(files, capsys, name, extra):
    code, out = check(capsys, "--strict", *extra, name)
    assert code == 1
    said = verdicts(out, name)
    assert "FAIL" in said and "ok" not in said
    assert not any(l.startswith("ok") for l in out.splitlines())  # -v's frame lines included


def test_the_file_line_keeps_its_summary(files, capsys):
    _, out = check(capsys, "--strict", "walk_dup.px")
    assert out.splitlines()[-1] == "FAIL walk_dup.px: 4 frames, 3x3, 2c; failed by --strict above"
    assert out.splitlines()[0].startswith("FAIL walk_dup.px:14: E_SAME_FRAMES: walk/1 and walk/2 are identical")
    _, out = check(capsys, "--strict", "orph.px")
    assert out.splitlines()[-1] == "FAIL orph.px: 1 frame, 1x1, 1c; failed by --strict above"


def test_v_lists_the_frames_under_the_files_fail(files, capsys):
    _, out = check(capsys, "--strict", "-v", "walk_dup.px")
    lines = out.splitlines()
    assert lines[1] == "FAIL walk_dup.px: 4 frames, 3x3, 2c; failed by --strict above"
    assert lines[2:] == [f"     walk_dup.px:walk/{i}: 3x3 2c" for i in range(4)]


def test_frames_failing_too_are_counted_and_listed(files, capsys):
    _, out = check(capsys, "--strict", "--size", "4x4", "walk_dup.px")
    assert "FAIL walk_dup.px: 4 of 4 frames fail; also failed by --strict above" in out
    assert "     FAIL walk_dup.px:walk/0: 3x3 2c; size 3x3 != 4x4" in out


def test_a_run_of_several_files(files, capsys):
    code, out = check(capsys, "--strict", "walk_dup.px", "orph.px", "clean.px")
    assert code == 1
    assert verdicts(out, "walk_dup.px") == ["FAIL", "FAIL"] and verdicts(out, "orph.px") == ["FAIL", "FAIL"]
    assert verdicts(out, "clean.px") == ["ok"]
    assert out.splitlines()[-1] == "3 files, 9 frames, 0 warnings, 2 failed"


def test_without_strict_it_is_ok_with_a_note(files, capsys):
    code, out = check(capsys, "walk_dup.px", "orph.px")
    assert code == 0
    assert verdicts(out, "walk_dup.px") == ["ok"] and verdicts(out, "orph.px") == ["ok"]
    assert "check --strict fails on it" in out


def test_an_empty_file_strict_fails_counts_no_warning(files, capsys):
    (files / "empty.px").write_text("")
    code, out = check(capsys, "--strict", "empty.px", "clean.px")
    assert code == 1
    assert verdicts(out, "empty.px") == ["FAIL"]
    assert out.splitlines()[-1] == "2 files, 4 frames, 0 warnings, 1 failed"


def test_a_slot_off_palette_fails_before_the_files_line(files, capsys):
    # the review's case: the slot's FAIL came after an 'ok' line for the same file
    (files / "slot.px").write_text("pxart 1\nk #000000 | #ff0000\n@frame a\nk\n@frame b\nk\n")
    (files / "pal.hex").write_text("#000000\n")
    for extra in ([], ["--strict"], ["-v"]):
        code, out = check(capsys, *extra, "--palette", "pal.hex", "slot.px")
        assert code == 1
        assert verdicts(out, "slot.px") == ["FAIL", "FAIL"] and not any(l.startswith("ok") for l in out.splitlines())
        assert "FAIL slot.px: 2 frames, 1x1, 1c; failed by its slots above" in out


def test_an_orphan_line_in_a_palette_file(files, capsys):
    (files / "pal.px").write_text("pxart 1\nk #000000\n@anim gone ms=5\n")
    code, out = check(capsys, "pal.px")
    assert code == 0 and "line 3: '@anim gone' names a group with no frames" in out
    assert "check --strict fails on it" in out
    code, out = check(capsys, "--strict", "pal.px")
    assert code == 1 and verdicts(out, "pal.px") == ["FAIL", "FAIL"]
    assert out.splitlines() == [
        "FAIL pal.px:3: E_SELECT: '@anim gone' names a group with no frames; remove the line or add frames to it",
        "FAIL pal.px: palette file, 1 key(s); failed by --strict above"]
