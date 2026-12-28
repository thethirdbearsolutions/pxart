"""A command that rewrites a file keeps each unknown @section, and the lines under it, where the file had it, rather
than at the end of the file: below the frame it followed (wherever that frame moves), else above the @ line that
followed it; one that ended the file stays last (PX-96)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pxart  # noqa: E402

SLIME = """pxart 1
k #222034
g #6abe30

@hitbox 2 6 12 10
@frame walk/0
.kk.
kggk

# a typo: pxart doesn't read this frame
@frames walk/1
.kk.
kgkk
@frame walk/2
kkkk
kggk
"""


def run(*argv):
    try:
        pxart.main([*map(str, argv)])
    except SystemExit as e:
        assert not e.code, e.code


def slime(tmp_path, text=SLIME):
    p = tmp_path / "slime.px"
    p.write_text(text)
    return p


def test_anim_set_adds_its_line_and_moves_nothing_else(tmp_path):
    p = slime(tmp_path)
    run("anim-set", f"{p}:walk", "ms=120")
    assert p.read_text() == SLIME.replace("g #6abe30\n\n", "g #6abe30\n\n@anim walk ms=120\n\n", 1)


def test_frames_rm_takes_out_only_that_frame(tmp_path):
    p = slime(tmp_path)
    run("frames", p, "--rm", "walk/2")
    assert p.read_text() == SLIME.replace("@frame walk/2\nkkkk\nkggk\n", "")


def test_a_removed_frame_below_a_section_leaves_it_above_the_next(tmp_path):
    p = slime(tmp_path)
    run("frames", p, "--rm", "walk/0")
    assert p.read_text() == SLIME.replace("@frame walk/0\n.kk.\nkggk\n", "")


def test_palette_add_puts_the_key_with_the_keys(tmp_path):
    p = slime(tmp_path)
    run("palette", p, "--add", "y=#fee761")
    assert p.read_text() == SLIME.replace("g #6abe30\n", "g #6abe30\ny #fee761\n", 1)


def test_a_typo_fixed_after_an_edit_plays_in_file_order(tmp_path):
    p = slime(tmp_path)
    run("anim-set", f"{p}:walk", "ms=120")
    p.write_text(p.read_text().replace("@frames walk/1", "@frame walk/1"))
    assert [f.id for f in pxart.parse(str(p)).frames] == ["walk/0", "walk/1", "walk/2"]


def test_a_stale_section_above_the_frames_stays_above_them(tmp_path):
    text = "pxart 1\nk #000000\n\n@Anim walk ms=120\n@frame walk/0\nk\n@frame walk/1\nk\n"
    p = slime(tmp_path, text)
    run("anim-set", f"{p}:walk", "ms=90")
    out = p.read_text().splitlines()
    assert out.index("@Anim walk ms=120") < out.index("@frame walk/0")
    assert "@anim walk ms=90" in out


def test_a_section_that_ends_the_file_stays_last(tmp_path):
    text = "pxart 1\nk #000000\n@frame a\nk\n\n@font\nname Tiny\n"
    p = slime(tmp_path, text)
    run("dup", f"{p}:a", "b")
    out = p.read_text()
    assert out.endswith("\n@font\nname Tiny\n") and "@frame b\n" in out


def test_a_section_between_variants_and_frames_reparses_the_same(tmp_path):
    text = ("pxart 1\nk #000000\nw #ffffff\n\n@variant night\nw #333333\n\n@meta\nauthor x\n"
            "@frame a\nkw\n")
    p = slime(tmp_path, text)
    run("palette", p, "--add", "q=#ff0000")
    doc = pxart.parse(str(p))
    assert doc.extensions == ["@meta", "author x"] and doc.variants["night"]
    out = p.read_text()
    assert out.index("@meta") < out.index("@frame a") and out.index("q #ff0000") < out.index("@variant night")


def test_a_section_below_a_frame_moves_with_it(tmp_path):
    p = slime(tmp_path)
    run("frames", p, "--move", "walk/2", "--before", "walk/0")
    p.write_text(p.read_text().replace("@frames walk/1", "@frame walk/1"))
    assert [f.id for f in pxart.parse(str(p)).frames] == ["walk/2", "walk/0", "walk/1"]
    lines = p.read_text().splitlines()
    assert lines[lines.index("@hitbox 2 6 12 10") + 1] == "@frame walk/0"  # above the frame it was above


def test_a_game_section_between_frames_stays_below_the_frame_above(tmp_path):
    text = "pxart 1\nk #000000\n@frame a\nk\n@hitbox 0 0 1 1\n@frame b\nk\n@frame c\nk\n"
    p = slime(tmp_path, text)
    run("frames", p, "--move", "b", "--after", "c")
    assert p.read_text() == "pxart 1\nk #000000\n@frame a\nk\n@hitbox 0 0 1 1\n@frame c\nk\n@frame b\nk\n"


def test_a_round_trip_through_three_rewrites(tmp_path):
    p = slime(tmp_path)
    run("anim-set", f"{p}:walk", "ms=120")
    run("palette", p, "--add", "y=#fee761")
    run("frames", p, "--rm", "walk/2")
    assert p.read_text() == SLIME.replace("g #6abe30\n\n", "g #6abe30\ny #fee761\n\n@anim walk ms=120\n\n", 1) \
        .replace("@frame walk/2\nkkkk\nkggk\n", "")


def test_crlf_is_kept_byte_for_byte(tmp_path):
    p = tmp_path / "slime.px"
    p.write_bytes(SLIME.replace("\n", "\r\n").encode())
    run("frames", p, "--rm", "walk/2")
    assert p.read_bytes() == SLIME.replace("@frame walk/2\nkkkk\nkggk\n", "").replace("\n", "\r\n").encode()


def test_an_anim_line_above_a_section_doesnt_take_it_up(tmp_path):
    text = ("pxart 1\nk #000000\n@frame w/0\nk\n@anim w ms=100\n@frames w/1\nk\n@anim v ms=50\n@frame w/2\nk\n"
            "@frame v/0\nk\n")
    p = slime(tmp_path, text)
    run("palette", p, "--add", "y=#ffffff")
    p.write_text(p.read_text().replace("@frames w/1", "@frame w/1"))
    assert [f.id for f in pxart.parse(str(p)).frames] == ["w/0", "w/1", "w/2", "v/0"]
