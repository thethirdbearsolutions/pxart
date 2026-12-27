"""check notes an @section pxart doesn't read, at its line, with the section it may be a typo for (PX-95)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pxart  # noqa: E402


def check(capsys, *argv):
    try:
        pxart.main(["check", *map(str, argv)])
        code = 0
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
    return code, capsys.readouterr().out


def test_a_typo_for_anim_is_noted_and_strict_fails_it(tmp_path, capsys):
    p = tmp_path / "a.px"
    p.write_text("pxart 1\nk #000000\ng #33aa33\n@anmi walk ms=90\n@frame walk/0\nkg\n@frame walk/1\ngk\n")
    code, out = check(capsys, p)
    assert code == 0
    assert (f"{p}: line 4: unknown section @anmi (did you mean @anim? as written, it does nothing): pxart keeps it and the lines under it as is, "
            "unread (check --strict fails on it)") in out
    assert out.splitlines()[-1].endswith("(check --strict fails on it)")
    code, out = check(capsys, "--strict", p)
    assert code == 1 and "E_UNKNOWN_SECTION: unknown section @anmi" in out


def test_a_typo_for_variant_in_a_palette_file(tmp_path, capsys):
    p = tmp_path / "pal.px"
    p.write_text("pxart 1\nk #000000\n@varient night\nk #111111\n")
    code, out = check(capsys, p)
    assert code == 0 and "line 3: unknown section @varient (did you mean @variant? as written, it does nothing)" in out
    assert out.splitlines()[0] == f"ok   {p}: palette file, 1 key(s)"


def test_a_section_of_a_games_own_lists_what_pxart_reads(tmp_path, capsys):
    p = tmp_path / "h.px"
    p.write_text("pxart 1\nk #000000\n@hitbox 0 0 4 4\n@frame a\nk\n")
    q = tmp_path / "plain.px"
    q.write_text("pxart 1\nk #000000\n@frame b\nk\n")
    code, out = check(capsys, p, q)  # two files: the note counts as a warning in the summary
    assert code == 0
    assert "line 3: unknown section @hitbox (pxart reads @frame @palette @ramp @variant @anim @still)" in out
    assert out.splitlines()[-1] == "2 files, 2 frames, 1 warning"


def test_font_sections_and_known_files_say_nothing(tmp_path, capsys):
    p = tmp_path / "f.px"
    p.write_text("pxart 1\nk #000000\n@font 5x7\n@frame a\nk\n")
    _, out = check(capsys, p)
    assert "unknown section" not in out
    examples = pathlib.Path(__file__).resolve().parent.parent / "examples"
    _, out = check(capsys, examples)
    assert "unknown section" not in out


def test_a_typo_for_palette_leads_the_errors_it_causes(tmp_path, capsys):
    # every row's keys come from the palette @pallete fails to import: the typo's line is the cause, said first
    (tmp_path / "pal.px").write_text("pxart 1\nk #000000\n")
    p = tmp_path / "hero.px"
    p.write_text("pxart 1\n@pallete pal.px\n@frame a\nk\n@frame b\nk\n")
    code, out = check(capsys, p)
    assert code == 1
    lines = out.splitlines()
    assert lines[0] == f"FAIL {p}: 2 error(s)"
    assert lines[1] == (f"     {p}: line 2: unknown section @pallete (did you mean @palette? as written, it does "
                        "nothing): pxart keeps it and the lines under it as is, unread (check --strict fails on it)")
    assert "E_UNKNOWN_KEY" in lines[2]
    code, out = check(capsys, "--strict", p)
    assert code == 1 and "E_UNKNOWN_SECTION: unknown section @pallete (did you mean @palette?)" in out
    assert "as written" not in out  # under --strict the error itself says it
