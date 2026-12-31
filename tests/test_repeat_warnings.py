"""anim/render/sheet WARN at a repeated @anim or variant-key line they don't use, and a sprite's check notes a key its
palette file's variant sets twice (PX-101)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pxart  # noqa: E402

PAL = "pxart 1\nk #101010\nw #ffcc00\n@variant night\nk #000000\nw #886600\n@variant night\nw #ffee88\n"
TORCH = ("pxart 1\n@palette pal.px\n@anim burn ms=120 repeat=0\n@anim burn ms=200\n"
         "@frame burn/0\n.w.\nkwk\n@frame burn/1\nw..\nkwk\n")


def run(capsys, *argv):
    pxart.WARNED.clear()
    try:
        pxart.main([*map(str, argv)])
        code = 0
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
    return code, capsys.readouterr().out


def files(tmp_path, monkeypatch, pal=PAL, torch=TORCH):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pal.px").write_text(pal)
    (tmp_path / "torch.px").write_text(torch)


def test_anim_warns_at_the_dropped_anim_line_naming_the_one_that_plays(tmp_path, monkeypatch, capsys):
    files(tmp_path, monkeypatch)
    code, out = run(capsys, "anim", "torch.px:burn")  # the ticket's FILE:group form
    assert code == 0
    assert ("WARNING: torch.px: line 3: @anim burn's repeat=0 ms=120 doesn't play: line 4's @anim burn replaces it, "
            "so this plays ms=200 (one line with every setting, the later value where lines disagree: "
            "pxart anim-set torch.px:burn repeat=0 ms=200)") in out
    assert "200ms" in out  # and it still plays, as before


def test_anim_says_nothing_when_the_later_line_keeps_every_setting(tmp_path, monkeypatch, capsys):
    files(tmp_path, monkeypatch, torch=TORCH.replace("@anim burn ms=200", "@anim burn ms=120 repeat=0"))
    code, out = run(capsys, "anim", "torch.px")
    assert code == 0 and "@anim burn" not in out


def test_render_sheet_and_anim_in_night_warn_at_the_dropped_key_line(tmp_path, monkeypatch, capsys):
    files(tmp_path, monkeypatch)
    warn = ("WARNING: pal.px: line 6: @variant night sets 'w' to #886600 here and to #ffee88 on line 8, and this "
            "command draws line 8's: keep the line with the color you mean")
    for argv in (["render", "torch.px", "--variant", "night", "-o", "r.png"],
                 ["sheet", "torch.px", "--variant", "night", "-o", "s.png"],
                 ["anim", "torch.px%night"]):
        code, out = run(capsys, *argv)
        assert code == 0 and out.count(warn) == 1, argv
    code, out = run(capsys, "render", "torch.px", "-o", "r.png")  # the base colors: nothing dropped
    assert "WARNING" not in out


def test_the_warning_is_on_the_sprites_own_repeated_key_too(tmp_path, monkeypatch, capsys):
    files(tmp_path, monkeypatch, torch="pxart 1\nk #101010\nw #ffcc00\n@variant night\nw #886600\nw #ffee88\n"
                                       "@frame a\nkw\n")
    code, out = run(capsys, "render", "torch.px", "--variant", "night", "-o", "r.png")
    assert ("WARNING: torch.px: line 5: @variant night sets 'w' to #886600 here and to #ffee88 on line 6") in out


def test_a_sprite_that_sets_the_key_itself_hears_nothing_of_its_palettes_repeat(tmp_path, monkeypatch, capsys):
    files(tmp_path, monkeypatch, torch=TORCH.replace("@anim burn ms=200\n", "@variant night\nw #ff0000\n"))
    code, out = run(capsys, "render", "torch.px", "--variant", "night", "-o", "r.png")
    assert "WARNING" not in out
    code, out = run(capsys, "check", "torch.px")
    assert "palette pal.px" not in out


def test_a_sprites_check_notes_its_palette_files_repeated_key(tmp_path, monkeypatch, capsys):
    files(tmp_path, monkeypatch)
    code, out = run(capsys, "check", "torch.px")
    assert code == 0
    assert ("torch.px: palette pal.px line 8: @variant night sets 'w' on lines 6 and 8, and line 8's #ffee88 wins "
            "over #886600, so this file's night draws 'w' in it: keep the line with the color you mean "
            "(check --strict fails on it)") in out
    code, out = run(capsys, "check", "--strict", "torch.px")
    assert code == 1
    assert "FAIL torch.px: E_DUP_SECTION: palette pal.px line 8: @variant night sets 'w' on lines 6 and 8" in out
    assert "ok   torch.px" not in out


def test_a_palette_file_importing_one_notes_it_too(tmp_path, monkeypatch, capsys):
    files(tmp_path, monkeypatch)
    (tmp_path / "outer.px").write_text("pxart 1\n@palette pal.px\nr #ff0000\n")
    code, out = run(capsys, "check", "outer.px")
    assert code == 0 and "outer.px: palette pal.px line 8: @variant night sets 'w' on lines 6 and 8" in out
    code, out = run(capsys, "check", "--strict", "outer.px")
    assert code == 1 and "FAIL outer.px: E_DUP_SECTION: palette pal.px line 8" in out


def test_the_same_color_twice_says_nothing(tmp_path, monkeypatch, capsys):
    files(tmp_path, monkeypatch, pal=PAL.replace("#ffee88", "#886600"))
    code, out = run(capsys, "check", "torch.px")
    assert "palette pal.px" not in out
    code, out = run(capsys, "render", "torch.px", "--variant", "night", "-o", "r.png")
    assert "WARNING" not in out


def test_a_sprite_that_never_draws_the_key_hears_nothing(tmp_path, monkeypatch, capsys):
    files(tmp_path, monkeypatch, torch=TORCH.replace(".w.\nkwk", "...\nkkk").replace("w..\nkwk", "k..\nkkk"))
    code, out = run(capsys, "check", "torch.px")
    assert "palette pal.px" not in out
    code, out = run(capsys, "check", "--strict", "torch.px")
    assert "E_DUP_SECTION: @variant" not in out
    code, out = run(capsys, "render", "torch.px", "--variant", "night", "-o", "r.png")
    assert "@variant night" not in out


def test_a_selection_that_never_draws_the_key_hears_nothing(tmp_path, monkeypatch, capsys):
    files(tmp_path, monkeypatch, torch="pxart 1\n@palette pal.px\n@frame a/0\nkw\n@frame b/0\nkk\n")
    code, out = run(capsys, "render", "torch.px:b/0", "--variant", "night", "-o", "r.png")
    assert code == 0 and "@variant night" not in out
    code, out = run(capsys, "check", "--strict", "torch.px:b")
    assert code == 0 and "E_DUP_SECTION" not in out
    code, out = run(capsys, "render", "torch.px:a/0", "--variant", "night", "-o", "r.png")
    assert "line 6: @variant night sets 'w'" in out


def test_three_anim_lines_credit_no_line_with_a_value_it_lacks(tmp_path, monkeypatch, capsys):
    files(tmp_path, monkeypatch, torch=TORCH.replace("@anim burn ms=120 repeat=0\n@anim burn ms=200\n",
                                                     "@anim burn ms=100\n@anim burn ms=150\n@anim burn repeat=0\n"))
    code, out = run(capsys, "anim", "torch.px:burn")
    assert "WARNING: torch.px: line 3: @anim burn's ms=100 doesn't play" in out
    assert "WARNING: torch.px: line 4: @anim burn's ms=150 doesn't play" in out
    assert "the later value where lines disagree: pxart anim-set torch.px:burn repeat=0 ms=150)" in out


def test_a_color_set_back_again_is_not_listed_as_beaten_by_itself(tmp_path, monkeypatch, capsys):
    files(tmp_path, monkeypatch, pal=PAL + "w #886600\n")
    (tmp_path / "pal.px").write_text(PAL.replace("@variant night\nw #ffee88\n", "@variant night\nw #ffee88\nw #886600\n"))
    code, out = run(capsys, "check", "torch.px")
    assert "line 9's #886600 wins over #ffee88, so" in out


def test_a_folder_strict_check_names_each_sprite(tmp_path, monkeypatch, capsys):
    files(tmp_path, monkeypatch)
    (tmp_path / "lamp.px").write_text(TORCH)
    code, out = run(capsys, "check", "--strict", ".")
    assert code == 1
    for f in ("torch.px", "lamp.px"):
        assert f"FAIL {f}: E_DUP_SECTION: palette pal.px line 8" in out
