"""check doesn't call a key that a @ramp names unused (PX-84): compose -o and crop -o keep a layer's undrawn ramp
keys on purpose, and the --remove the note printed would have trimmed the ramp."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pxart  # noqa: E402


def check(tmp_path, capsys, text):
    (tmp_path / "s.px").write_text(text)
    try:
        code = pxart.main(["check", str(tmp_path / "s.px")]) or 0
    except SystemExit as e:
        code = e.code
    return code, capsys.readouterr().out


def test_own_ramp_keys_arent_unused_and_the_remove_leaves_them(tmp_path, capsys):
    code, out = check(tmp_path, capsys, "pxart 1\nf #102010\nF #204020\ng #40a040\nz #ff00ff\n@ramp leaf f F g\n\nF\n")
    assert code == 0
    assert f"unused keys z (no frame draws with it: 'pxart palette {tmp_path / 's.px'} --remove z'" in out
    assert "fg" not in out.split("unused keys")[1].split("(")[0]


def test_imported_ramp_keys_arent_unused(tmp_path, capsys):
    (tmp_path / "pal.px").write_text("pxart 1\na #000000\n@ramp leaf f F g\nf #102010\nF #204020\ng #40a040\n")
    _, out = check(tmp_path, capsys, "pxart 1\n@palette pal.px\nf #102010\nF #204020\ng #40a040\n\na\n")
    assert "unused keys" not in out


def test_no_ramp_still_gets_the_note(tmp_path, capsys):
    _, out = check(tmp_path, capsys, "pxart 1\nf #102010\nF #204020\n\nF\n")
    assert "unused keys f" in out


def test_a_local_ramp_of_the_same_name_hides_the_imported_ones_keys(tmp_path, capsys):
    (tmp_path / "pal.px").write_text("pxart 1\nf #102010\nF #204020\ng #40a040\n@ramp leaf f F g\n")
    _, out = check(tmp_path, capsys, "pxart 1\n@palette pal.px\ng #50b050\nc #000000\nC #111111\n@ramp leaf c C\n\nfF\n")
    assert "unused keys g " in out  # pal.px's leaf isn't this file's leaf: its g isn't a ramp key here


def test_compose_then_check_flags_only_the_stray_key(tmp_path, capsys):
    (tmp_path / "tree.px").write_text("pxart 1\nf #102010\nF #204020\ng #40a040\nz #ff00ff\n@ramp leaf f F g\n\nfF\n")
    out = tmp_path / "scene.px"
    for args in (["compose", "-o", str(out), f"{tmp_path / 'tree.px'}@0,0", "--size", "2x1"], ["check", str(out)]):
        capsys.readouterr()
        try:
            assert pxart.main(args) in (0, None)
        except SystemExit as e:
            assert e.code in (0, None)
    got = capsys.readouterr().out
    assert f"unused keys gz (no frame draws with them: 'pxart palette {out} --remove g,z'" not in got
    assert f"'pxart palette {out} --remove z'" in got and "@ramp leaf" in out.read_text()
