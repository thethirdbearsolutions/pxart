"""A misspelt section (@frames for @frame, @varient for @variant) is no longer silent outside check: every other
command that reads the file prints one WARNING at its line, an unknown frame id names a near-miss @frames line, and
E_NO_FRAMES says which section took the rows (PX-98)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pxart  # noqa: E402

# The loop's hero: a 4-frame walk whose third header is spelt @frames.
HERO = """pxart 1
. transparent
o #000000
e #ff0000
c #00ff00
@anim walk/right ms=120
@frame walk/right/0
.oo.
oeco
.oo.
@frame walk/right/1
.oo.
ocoo
o..o
@frames walk/right/2
.oo.
oeoo
.oo.
@frame walk/right/3
.oo.
oooc
o..o
"""
SAID = ("hero.px: line 15: @frames walk/right/2 isn't a section pxart reads (did you mean @frame?), so this command "
        "doesn't read it or the 3 lines under it (an edit leaves them as written): fix its name first")
TAIL = "line 15 has '@frames walk/right/2', which pxart doesn't read (did you mean @frame?)"

LAMP = "pxart 1\n. transparent\no #222222\ny #ffee88\n@varient night\ny #ffcc44\no #111111\n.oo.\noyyo\n.oo.\n"


def run(capsys, *argv):
    try:
        pxart.main([*map(str, argv)])
        code = 0
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
        if isinstance(e.code, str):
            return code, capsys.readouterr().out + e.code
    got = capsys.readouterr()
    return code, got.out + got.err


def hero(tmp_path, monkeypatch, text=HERO):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "hero.px").write_text(text)
    return "hero.px"


def test_render_sheet_and_anim_warn_once_at_the_line(tmp_path, capsys, monkeypatch):
    hero(tmp_path, monkeypatch)
    for argv in (("render", "hero.px", "-o", "r.png"), ("sheet", "hero.px", "-o", "s.png"),
                 ("anim", "hero.px:walk/right", "-o", "a.gif")):
        code, out = run(capsys, *argv)
        assert code == 0, out
        assert out.count("WARNING: " + SAID) == 1, (argv, out)


def test_whole_file_edits_warn(tmp_path, capsys, monkeypatch):
    hero(tmp_path, monkeypatch)
    for argv in (("palette", "hero.px", "--remove", "e", "--to", "o", "--dry-run"),
                 ("flip", "hero.px", "--dry-run"),
                 ("frames", "hero.px", "--rename", "walk/right", "walk/east", "--dry-run"),
                 ("new", "hero.px:walk/right/2", "--size", "4x3", "--dry-run"),
                 ("extract", "hero.px:walk/right/0", "-o", "ex.px")):
        code, out = run(capsys, *argv)
        assert code == 0, (argv, out)
        assert "WARNING: " + SAID in out, (argv, out)


def test_check_keeps_its_note_and_prints_no_warning(tmp_path, capsys, monkeypatch):
    hero(tmp_path, monkeypatch)
    code, out = run(capsys, "check", "hero.px")
    assert code == 0
    assert "line 15: unknown section @frames (did you mean @frame?" in out
    assert "WARNING" not in out


def test_a_games_own_section_gets_no_warning(tmp_path, capsys, monkeypatch):
    hero(tmp_path, monkeypatch, HERO.replace("@frames walk/right/2", "@hitbox walk/right/2"))
    code, out = run(capsys, "render", "hero.px", "-o", "r.png")
    assert code == 0
    assert "WARNING" not in out


def test_unknown_frame_ids_name_the_near_miss_line(tmp_path, capsys, monkeypatch):
    hero(tmp_path, monkeypatch)
    for argv in (("frames", "hero.px", "--rm", "walk/right/2"),
                 ("dup", "hero.px:walk/right/2", "walk/right/9"),
                 ("render", "hero.px:walk/right/2", "-o", "r.png"),
                 ("frames", "hero.px:walk/right/0", "--after", "walk/right/2")):
        code, out = run(capsys, *argv)
        assert code == 1, (argv, out)
        assert "E_SELECT" in out and TAIL in out, (argv, out)


def test_an_unrelated_missing_id_gets_no_tail(tmp_path, capsys, monkeypatch):
    hero(tmp_path, monkeypatch)
    code, out = run(capsys, "frames", "hero.px", "--rm", "walk/right/7")
    assert code == 1
    assert "doesn't read" not in out


def test_no_frames_names_the_section_that_took_the_rows(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "lamp.px").write_text(LAMP)
    code, out = run(capsys, "render", "lamp.px", "-o", "l.png")
    assert code == 1
    assert ("E_NO_FRAMES: no grid rows; line 5's @varient night (did you mean @variant?) isn't a section pxart reads, "
            "so the rows under it are skipped with it") in out


def test_a_palette_file_read_directly_warns(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pal.px").write_text("pxart 1\na #ff0000\n@ramps fire a\n")
    code, out = run(capsys, "palette", "pal.px", "--add", "b=#00ff00", "--dry-run")
    assert code == 0, out
    assert ("WARNING: pal.px: line 3: @ramps fire a isn't a section pxart reads (did you mean @ramp?), so this "
            "command doesn't read it (an edit leaves them as written): fix its name first") in out


def test_the_line_comes_before_a_guess_at_another_frame(tmp_path, capsys, monkeypatch):
    hero(tmp_path, monkeypatch)
    code, out = run(capsys, "frames", "hero.px", "--rm", "walk/right/2")
    assert code == 1 and TAIL in out and "did you mean 'walk/right/3'" not in out


def test_rename_diff_and_ramp_errors_name_the_line(tmp_path, capsys, monkeypatch):
    hero(tmp_path, monkeypatch)
    code, out = run(capsys, "frames", "hero.px", "--rename", "walk/right/2", "walk/right/9")
    assert code == 1 and TAIL in out
    (tmp_path / "good.px").write_text(HERO.replace("@frames", "@frame"))
    code, out = run(capsys, "diff", "good.px", "hero.px")
    assert code == 1 and "A has walk/right/2 and B hasn't (hero.px " + TAIL + ")" in out
    (tmp_path / "r.px").write_text(HERO.replace("@anim walk/right ms=120", "@ramps red o e"))
    code, out = run(capsys, "shade", "r.px:walk/right/0", "--ramp", "@red", "--dry-run")
    assert code == 1 and "line 6 has '@ramps red o e', which pxart doesn't read (did you mean @ramp?)" in out


def test_a_folder_scan_for_importers_stays_quiet(tmp_path, capsys, monkeypatch):
    hero(tmp_path, monkeypatch)
    (tmp_path / "pal.px").write_text("pxart 1\nz #123456\n")
    code, out = run(capsys, "palette", "pal.px", "--remove", "z")
    assert code == 0, out
    assert "WARNING" not in out


def test_an_empty_frame_names_the_section_that_took_its_rows(tmp_path, capsys, monkeypatch):
    hero(tmp_path, monkeypatch, HERO.replace("@frame walk/right/0\n", "@frame walk/right/0\n@hitbox 1 1 2 2\n"))
    code, out = run(capsys, "render", "hero.px", "-o", "r.png")
    assert code == 1
    assert ("E_EMPTY_FRAME (frame walk/right/0): frame has no rows; line 8's @hitbox isn't a section pxart reads, so "
            "the rows under it are its own: move it below the frame's rows") in out


def test_a_folder_scan_skips_palette_files_too(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pal.px").write_text("pxart 1\nz #123456\n")
    (tmp_path / "other.px").write_text("pxart 1\nq #654321\n@ramps r q\n")  # a palette file, typo'd, unrelated
    code, out = run(capsys, "palette", "pal.px", "--remove", "z")
    assert code == 0, out
    assert "WARNING" not in out


def test_parse_after_main_is_quiet(tmp_path, capsys, monkeypatch):
    hero(tmp_path, monkeypatch)
    run(capsys, "render", "hero.px", "-o", "r.png")
    pxart.WARNED.clear()
    pxart.parse(tmp_path / "hero.px")
    assert "WARNING" not in capsys.readouterr().out


def test_empty_frame_names_the_section_holding_the_rows(tmp_path, capsys, monkeypatch):
    text = "pxart 1\n. transparent\na #000000\n@frame x\n@meta tag\n@hitbox 1 1 2 2\naa\n@frame y\naa\n"
    hero(tmp_path, monkeypatch, text)
    code, out = run(capsys, "render", "hero.px", "-o", "r.png")
    assert code == 1
    assert "line 6's @hitbox isn't a section pxart reads" in out and "@meta" not in out
    hero(tmp_path, monkeypatch, "pxart 1\n. transparent\na #000000\n@frame y\n@anim y\n@hitbox 1\n@frame z\naa\n")
    code, out = run(capsys, "render", "hero.px", "-o", "r.png")
    assert code == 1 and "E_EMPTY_FRAME" in out and "@hitbox" not in out


def test_no_frames_names_a_games_section_that_took_the_rows(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "lamp.px").write_text(LAMP.replace("@varient night\ny #ffcc44\no #111111\n", "@hitbox 0 0 4 3\n"))
    code, out = run(capsys, "render", "lamp.px", "-o", "l.png")
    assert code == 1
    assert ("E_NO_FRAMES: no grid rows; line 5's @hitbox 0 0 4 3 isn't a section pxart reads, so the rows under it "
            "are skipped with it") in out


def test_a_ramp_typo_in_an_imported_palette_is_named(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pal.px").write_text("pxart 1\n. transparent\na #000000\nb #ffffff\n@ramps shade a b\n")
    (tmp_path / "spr.px").write_text("pxart 1\n@palette pal.px\n@frame s\nab\n")
    code, out = run(capsys, "shade", "spr.px:s", "--ramp", "@shade", "--dry-run")
    assert code == 1
    assert "palette pal.px line 5 has '@ramps shade a b', which pxart doesn't read (did you mean @ramp?)" in out
