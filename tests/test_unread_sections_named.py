"""A hyphenated unknown section (@hit-box) gets check's note like any other, and a section above the palette that
took its key lines is named by the first error it causes (PX-102)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pxart  # noqa: E402


def run(capsys, *argv):
    pxart.WARNED.clear()
    try:
        pxart.main([*map(str, argv)])
        code = 0
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
        if isinstance(e.code, str):
            return code, capsys.readouterr().out + e.code
    got = capsys.readouterr()
    return code, got.out + got.err


SPRITE = "pxart 1\n. transparent\nk #000000\nw #ffffff\n{sec}\n@frame a\nkw\nwk\n"


def test_a_hyphenated_section_is_noted_by_plain_check(tmp_path, capsys):
    for sec in ("@hit-box 2 4 12 12", "@frame-events", "@anim-set", "@hit.box 1", "@-hitbox", "@hit:box"):
        p = tmp_path / "h.px"
        p.write_text(SPRITE.format(sec=sec))
        code, out = run(capsys, "check", p)
        word = sec.split()[0]
        assert code == 0 and f"line 5: unknown section {word}" in out, sec
        assert "unread (check --strict fails on it)" in out
        code, out = run(capsys, "check", "--strict", p)
        assert code == 1 and f"E_UNKNOWN_SECTION: unknown section {word}" in out


def test_plain_and_strict_agree_on_a_hyphenated_did_you_mean(tmp_path, capsys):
    p = tmp_path / "m.px"
    p.write_text(SPRITE.format(sec="@my-anim walk"))
    code, out = run(capsys, "check", p)
    assert "unknown section @my-anim (did you mean @anim?" in out
    code, out = run(capsys, "check", "--strict", p)
    assert "unknown section @my-anim (did you mean @anim?)" in out


def test_a_game_section_above_the_palette_is_named_once(tmp_path, capsys):
    p = tmp_path / "top.px"
    p.write_text("pxart 1\n@hitbox 2 4 12 12\n. transparent\nk #000000\nw #ffffff\n@variant night\nw #888888\n"
                 "@frame a\nkw\nwk\n")
    for argv in (["check", p], ["render", p, "-o", tmp_path / "x.png"]):
        code, out = run(capsys, *argv)
        assert code == 1
        hint = ("line 2's @hitbox isn't a section pxart reads, and it took the key lines under it (k w): move it "
                "below the palette")
        assert out.count(hint) == 1, argv
        first = next(line for line in out.splitlines() if "E_UNKNOWN_KEY" in line)
        assert hint in first


def test_a_variant_key_alone_gets_the_hint_too(tmp_path, capsys):
    p = tmp_path / "v.px"
    p.write_text("pxart 1\nk #000000\n@hitbox 1 1 2 2\nw #ffffff\n@variant night\nw #888888\n@frame a\nkk\n")
    code, out = run(capsys, "check", p)
    assert code == 1
    assert ("E_VARIANT_KEY: @variant night sets 'w', which the base palette doesn't define; line 3's @hitbox isn't a "
            "section pxart reads, and it took the key lines under it (w): move it below the palette") in out


def test_a_section_below_the_palette_changes_nothing(tmp_path, capsys):
    p = tmp_path / "ok.px"
    p.write_text(SPRITE.format(sec="@hitbox 2 4 12 12"))
    code, out = run(capsys, "check", p)
    assert code == 0 and "took the key lines" not in out


def test_odd_names_above_the_palette_get_the_hint_too(tmp_path, capsys):
    for word in ("@hit.box", "@-hitbox"):
        p = tmp_path / "o.px"
        p.write_text(f"pxart 1\n{word} 1 2\nk #000000\n@frame a\nkk\n")
        code, out = run(capsys, "check", p)
        assert code == 1 and f"line 2's {word} isn't a section pxart reads, and it took the key lines under it (k)" in out


def test_a_section_below_the_frames_is_not_blamed(tmp_path, capsys):
    p = tmp_path / "a.px"
    p.write_text("pxart 1\n. transparent\nk #000000\n@frame a\nkr\n@sfx\nr hit.wav\n")
    code, out = run(capsys, "check", p)
    assert code == 1 and "E_UNKNOWN_KEY" in out and "took the key lines" not in out


def test_a_section_between_palette_and_frames_is_named(tmp_path, capsys):
    p = tmp_path / "b.px"
    p.write_text("pxart 1\nk #000000\n@extra-colors\nr #ff0000\n@frame a\nkr\n")
    code, out = run(capsys, "check", p)
    assert "line 3's @extra-colors isn't a section pxart reads, and it took the key lines under it (r)" in out


def test_the_earliest_section_that_took_a_key_is_named(tmp_path, capsys):
    p = tmp_path / "c.px"
    p.write_text("pxart 1\n@hitbox 1 2\nr #ff0000\nk #000000\n@frame a\nkr\n@sfx\nr hit.wav\n")
    code, out = run(capsys, "check", p)
    assert "line 2's @hitbox isn't a section pxart reads, and it took the key lines under it (r k)" in out
    assert "@sfx isn't" not in out


def test_a_ramp_error_comes_first_and_names_it(tmp_path, capsys):
    p = tmp_path / "d.px"
    p.write_text("pxart 1\n@hitbox 1 2\nk #000000\nw #ffffff\n@ramp skin k w\n@frame a\nkw\n")
    code, out = run(capsys, "check", p)
    first = next(line for line in out.splitlines() if "E_UNKNOWN_KEY" in line)
    assert "@ramp skin names 'k' 'w'; line 2's @hitbox isn't a section pxart reads" in first
    assert "palette --add" not in first


def test_an_imported_palette_files_section_is_named_with_its_file(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pal.px").write_text("pxart 1\n@hit-box 1 2\nk #000000\nw #ffffff\n")
    (tmp_path / "spr.px").write_text("pxart 1\n@palette pal.px\n@frame a\nkw\n")
    for argv in (["check", "spr.px"], ["render", "spr.px", "-o", "x.png"]):
        code, out = run(capsys, *argv)
        assert code == 1
        assert ("palette pal.px line 2's @hit-box isn't a section pxart reads, and it took the key lines under it "
                "(k w): move it below the palette") in out, argv
