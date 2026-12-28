"""A typo'd @section in a palette file is seen from the sprite that imports it: check notes it at the palette file's
line, and an unknown --variant names it (PX-97)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pxart  # noqa: E402

PAL = "pxart 1\nk #222034\nw #eeeeee\n\n@varient night\nw #333344\n"
HERO = "pxart 1\n@palette pal.px\n@frame idle\nkwk\nwkw\n"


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


def files(tmp_path, pal=PAL, hero=HERO):
    (tmp_path / "pal.px").write_text(pal)
    (tmp_path / "hero.px").write_text(hero)
    return tmp_path / "hero.px"


def test_check_on_the_sprite_notes_the_palette_files_typo(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    files(tmp_path)
    code, out = run(capsys, "check", "hero.px")
    assert code == 0
    assert ("hero.px: palette pal.px line 5: unknown section @varient (did you mean @variant? as written, it does "
            "nothing)") in out


def test_render_names_the_typod_line_for_a_missing_variant(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    files(tmp_path)
    for cmd in (["render", "hero.px", "--variant", "night", "-o", "x.png"],
                ["sheet", "hero.px", "--variant", "night", "-o", "s.png"]):
        code, out = run(capsys, *cmd)
        assert code == 1
        assert ("E_SELECT: unknown variant 'night' (have: none); pal.px line 5 has @varient night, which pxart "
                "doesn't read (did you mean @variant?)") in out


def test_a_typo_in_the_sprite_itself_is_named_too(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "lamp.px").write_text("pxart 1\nk #000000\n@Variant night\nk #111111\n@frame a\nk\n")
    code, out = run(capsys, "render", "lamp.px", "--variant", "night", "-o", "x.png")
    assert code == 1 and "this file line 3 has @Variant night, which pxart doesn't read" in out


def test_a_nested_import_is_named_from_the_sprites_folder(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "base.px").write_text("pxart 1\nq #ff0000\n@Variant dusk\nq #880000\n")
    (tmp_path / "mid.px").write_text("@palette sub/base.px\nz #00ff00\n")
    (tmp_path / "two.px").write_text("@palette mid.px\n@frame a\nqz\n")
    code, out = run(capsys, "check", "two.px")
    assert code == 0 and "two.px: palette sub/base.px line 3: unknown section @Variant (did you mean @variant?" in out
    code, out = run(capsys, "check", "mid.px")
    assert "mid.px: palette sub/base.px line 3: unknown section @Variant" in out


def test_a_games_own_section_in_a_palette_file_is_left_to_that_file(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    files(tmp_path, pal="pxart 1\nk #222034\nw #eeeeee\n@hitbox 0 0 2 2\n")
    code, out = run(capsys, "check", "hero.px")
    assert code == 0 and "hitbox" not in out
    code, out = run(capsys, "render", "hero.px", "--variant", "night", "-o", "x.png")
    assert code == 1 and out.rstrip().endswith("(have: none)")


def test_a_variant_that_exists_beside_the_typo_renders(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    files(tmp_path, pal=PAL + "\n@variant dusk\nw #888888\n")
    code, out = run(capsys, "render", "hero.px", "--variant", "dusk", "-o", "x.png")
    assert code == 0
    code, out = run(capsys, "render", "hero.px", "--variant", "night", "-o", "x.png")
    assert code == 1 and "(have: dusk); pal.px line 5 has @varient night" in out


def test_a_night_of_its_own_beside_a_typod_import_warns_when_drawn(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    files(tmp_path, hero=HERO.replace("@frame idle", "f #ffcc00\n@variant night\nf #ffdd44\n@frame idle")
          .replace("kwk", "kwf"))
    for cmd in (["render", "hero.px", "--variant", "night", "-o", "x.png"],
                ["sheet", "hero.px", "--variant", "night", "-o", "s.png"]):
        code, out = run(capsys, *cmd)
        assert code == 0
        assert out.count("WARNING: hero.px: night leaves w at its base color: its night color is under @varient "
                         "night (pal.px line 5), which pxart doesn't read (did you mean @variant?)") == 1


def test_an_unrelated_variant_name_gets_no_typo_hint(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    files(tmp_path)
    code, out = run(capsys, "render", "hero.px", "--variant", "dawn", "-o", "x.png")
    assert code == 1 and out.rstrip().endswith("(have: none)")
    code, out = run(capsys, "render", "hero.px", "--variant", "nite", "-o", "x.png")
    assert code == 1 and "pal.px line 5 has @varient night" in out


def test_the_palette_file_is_named_from_where_the_command_is_typed(tmp_path, capsys, monkeypatch):
    (tmp_path / "art").mkdir()
    files(tmp_path / "art")
    monkeypatch.chdir(tmp_path)
    code, out = run(capsys, "check", "art/hero.px")
    assert "art/hero.px: palette art/pal.px line 5: unknown section @varient" in out


def test_a_palette_file_reached_twice_is_noted_once(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    files(tmp_path)
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "a.px").write_text("@palette ../pal.px\n")
    (tmp_path / "b.px").write_text("@palette pal.px\n")
    (tmp_path / "dia.px").write_text("@palette sub/a.px\n@palette b.px\n@frame idle\nkw\n")
    code, out = run(capsys, "check", "dia.px")
    assert out.count("palette pal.px line 5: unknown section @varient") == 1
    code, out = run(capsys, "render", "dia.px", "--variant", "night", "-o", "x.png")
    assert out.count("pal.px line 5 has @varient night") == 1


def test_a_maps_missing_variant_names_the_typo(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    files(tmp_path)
    (tmp_path / "m.map").write_text("H hero.px\nG hero.px:idle\n\nHG\n")
    code, out = run(capsys, "scene", "--map", "m.map", "--variant", "night", "-o", "s.png")
    assert code == 1 and "no legend file has @variant 'night'" in out
    assert out.count("; pal.px line 5 has @varient night, which pxart doesn't read (did you mean @variant?)") == 1


def test_no_warning_when_the_typod_lines_are_all_set_or_empty(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for pal in ("pxart 1\nk #222034\nw #eeeeee\n@varient night\n", PAL):
        files(tmp_path, pal=pal, hero=HERO.replace("@frame idle", "@variant night\nw #101010\n@frame idle"))
        code, out = run(capsys, "render", "hero.px", "--variant", "night", "-o", "x.png")
        assert code == 0 and "WARNING" not in out


def test_the_warning_is_once_for_many_frames(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    files(tmp_path, hero="pxart 1\n@palette pal.px\nf #ffcc00\n@variant night\nf #ffdd44\n"
          + "".join(f"@frame walk/{i}\nkwf\n" for i in range(3)))
    code, out = run(capsys, "sheet", "hero.px", "--variant", "night", "-o", "s.png")
    assert code == 0 and out.count("WARNING") == 1
