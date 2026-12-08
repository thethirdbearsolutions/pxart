"""palette FILE --harden (PX-22): the see-through colors an import left on a .px's own key and @variant lines made
opaque (alpha 128 and up) or clear (under 128), as from-png --hard-edges does to a PNG, without importing again."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pxart  # noqa: E402


def run(capsys, *args):
    try:
        code = pxart.main(list(args)) or 0
    except SystemExit as e:
        code = e.code
    got = capsys.readouterr()
    return code, got.out + got.err + (code if isinstance(code, str) else "")


SOFT = """pxart 1
k #000000
# the soft edge
e #ff000099
f #ff000040
g #00ff00c0 | #0000ff30
@ramp red k e f
@variant night
e #330000aa

kefg
kffg
"""


def test_harden_makes_strong_alpha_opaque_and_cuts_faint_keys(tmp_path, capsys):
    p = tmp_path / "s.px"
    p.write_text(SOFT)
    code, out = run(capsys, "palette", str(p), "--harden")
    assert code == 0
    assert "made e g opaque (3 px)" in out
    assert "cut f (faint, under 128): erased 3 px, removed f" in out
    assert "@ramp red now k e" in out and "@variant night: made e opaque" in out
    text = p.read_text()
    assert "# the soft edge\ne #ff0000\n" in text  # its comment stays with it
    assert "f #" not in text and "g #00ff00 | transparent\n" in text  # a slot's every color hardened
    assert "e #330000\n" in text and "ke.g\nk..g\n" in text
    code, out = run(capsys, "check", "--strict", str(p))
    assert code == 0 and "see-through" not in out


def test_a_second_run_changes_nothing(tmp_path, capsys):
    p = tmp_path / "s.px"
    p.write_text(SOFT)
    run(capsys, "palette", str(p), "--harden")
    before = p.read_text()
    code, out = run(capsys, "palette", str(p), "--harden")
    assert code == 0 and "opaque or transparent already" in out and "no change" in out
    assert p.read_text() == before


def test_dry_run_and_o_leave_file_alone(tmp_path, capsys):
    p = tmp_path / "s.px"
    p.write_text(SOFT)
    code, out = run(capsys, "palette", str(p), "--harden", "--dry-run")
    assert code == 0 and "+e #ff0000" in out and "(dry run; nothing written)" in out
    code, out = run(capsys, "palette", str(p), "--harden", "-o", str(tmp_path / "h.px"))
    assert code == 0 and p.read_text() == SOFT and "e #ff0000\n" in (tmp_path / "h.px").read_text()


def test_a_key_faint_by_day_but_lit_at_night_keeps_its_line(tmp_path, capsys):
    p = tmp_path / "s.px"
    p.write_text("pxart 1\nk #000000\nh #ffff0030\n@variant night\nh #ffff00\n\nkh\n")
    code, out = run(capsys, "palette", str(p), "--harden")
    assert code == 0 and "cut h (faint, under 128) to transparent in the base (h still draws in a variant or as a slot alternative)" in out
    assert "h transparent\n" in p.read_text() and "kh\n" in p.read_text()


def test_a_palette_file_keeps_its_faint_keys_as_transparent_lines(tmp_path, capsys):
    pal = tmp_path / "pal.px"
    pal.write_text("pxart 1\na #11223380\nb #11223340\n")
    code, out = run(capsys, "palette", str(pal), "--harden")
    assert code == 0 and "made a opaque;" in out and "kept as lines" in out
    assert pal.read_text() == "pxart 1\na #112233\nb transparent\n"


def test_imported_soft_keys_are_left_and_their_file_named(tmp_path, capsys):
    (tmp_path / "pal.px").write_text("pxart 1\nP #12345680\n")
    p = tmp_path / "s.px"
    p.write_text("pxart 1\n@palette pal.px\nk #000000\n\nkP\n")
    code, out = run(capsys, "palette", str(p), "--harden")
    assert code == 0
    assert f"P is see-through in {tmp_path / 'pal.px'}, which this leaves alone" in out
    assert f"pxart palette {tmp_path / 'pal.px'} --harden" in out and "no change" in out


def test_check_prints_the_harden_for_see_through_keys(tmp_path, capsys, monkeypatch):
    p = tmp_path / "s.px"
    p.write_text(SOFT)
    code, out = run(capsys, "check", str(p))
    assert f"if they're soft edges from an import, pxart palette {p} --harden makes them opaque" in out
    (tmp_path / "pal.px").write_text("pxart 1\nP #12345680\n")
    (tmp_path / "t.px").write_text("pxart 1\n@palette pal.px\nk #000000\n\nkP\n")
    monkeypatch.chdir(tmp_path)
    code, out = run(capsys, "check", "t.px")
    assert "pxart palette pal.px --harden" in out  # all from the import: its file is the one to harden


def test_harden_goes_alone(tmp_path, capsys):
    p = tmp_path / "s.px"
    p.write_text(SOFT)
    code, out = run(capsys, "palette", str(p), "--harden", "--order", "k")
    assert code != 0 and "--harden recolors FILE's see-through keys: give it alone, not with --order" in out
    assert p.read_text() == SOFT


def test_slot_alternatives_are_said_apart_from_the_base(tmp_path, capsys):
    p = tmp_path / "s.px"
    p.write_text("pxart 1\nf #e0ac69 | #f5cfa020 | #c6864299\n\nff\n")
    code, out = run(capsys, "palette", str(p), "--harden")
    assert code == 0 and "made f opaque" not in out  # its base never was see-through
    assert "slot f: 1 alternative made opaque and 1 cut to transparent" in out
    assert "f #e0ac69 | transparent | #c68642\n" in p.read_text()


def test_a_removed_keys_variant_line_is_not_said_twice(tmp_path, capsys):
    p = tmp_path / "s.px"
    p.write_text("pxart 1\nk #000000\nz #74c8d440\n@variant night\nz #74c8d420\n\nkz\n")
    code, out = run(capsys, "palette", str(p), "--harden")
    assert code == 0 and "removed z (and its line in @variant night)" in out and "@variant night:" not in out


def test_a_key_hardened_onto_another_keys_color_gets_the_merge(tmp_path, capsys):
    p = tmp_path / "s.px"
    p.write_text("pxart 1\nn #2c4a82\nx #2c4a82a0\n\nnx\n")
    code, out = run(capsys, "palette", str(p), "--harden")
    assert code == 0
    assert f"x now draws as n in the base and every variant (to merge them: pxart palette {p} --remove x --to n)" in out


def test_harden_with_in_is_refused(tmp_path, capsys):
    p = tmp_path / "s.px"
    p.write_text(SOFT)
    code, out = run(capsys, "palette", str(p), "--harden", "--in", str(tmp_path))
    assert code != 0 and "give it alone, not with --in" in out and p.read_text() == SOFT


def test_a_faint_slot_base_with_opaque_alternatives_keeps_its_pixels(tmp_path, capsys):
    p = tmp_path / "s.px"
    p.write_text("pxart 1\nf #e0ac6920 | #c68642 | #8d5524\n\nff\n")
    code, out = run(capsys, "palette", str(p), "--harden")
    assert code == 0 and "erased" not in out and "still draws in a variant or as a slot alternative" in out
    assert p.read_text() == "pxart 1\nf transparent | #c68642 | #8d5524\n\nff\n"


def test_two_keys_hardened_alike_get_the_merge(tmp_path, capsys):
    p = tmp_path / "s.px"
    p.write_text("pxart 1\na #ff000099\nb #ff0000aa\n\nab\n")
    code, out = run(capsys, "palette", str(p), "--harden")
    assert code == 0 and f"b now draws as a in the base and every variant (to merge them: pxart palette {p} --remove " \
        "b --to a)" in out and "a now draws as" not in out


def test_a_faint_local_line_over_an_imported_key_is_erased_and_removed(tmp_path, capsys):
    (tmp_path / "pal.px").write_text("pxart 1\nP #123456\n")
    p = tmp_path / "s.px"
    p.write_text("pxart 1\n@palette pal.px\nk #000000\nP #12345620\n\nkP\n")
    code, out = run(capsys, "palette", str(p), "--harden")
    assert code == 0 and "cut P (faint, under 128): erased 1 px, removed P" in out
    assert p.read_text() == "pxart 1\n@palette pal.px\nk #000000\n\nk.\n"


def test_a_palette_files_faint_keys_get_no_merge_hint(tmp_path, capsys):
    pal = tmp_path / "pal.px"
    pal.write_text("pxart 1\nx transparent\nb #11223340\n")
    code, out = run(capsys, "palette", str(pal), "--harden")
    assert code == 0 and "kept as lines" in out and "now draws as" not in out
