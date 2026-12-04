"""autotile (PX-37): each land cell of a .map gets the edge piece its eight neighbours call for, from a set of frames
named by their land neighbours, and a neighbourhood the set has no piece for is an error naming it."""
import itertools
import pathlib
import sys

import pytest
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pxart  # noqa: E402

DIRS = ("n", "e", "s", "w", "ne", "se", "sw", "nw")
STEP = {"n": (0, -1), "e": (1, 0), "s": (0, 1), "w": (-1, 0), "ne": (1, -1), "se": (1, 1), "sw": (-1, 1), "nw": (-1, -1)}


def run(*argv):
    """(exit code, the error text or '')."""
    try:
        pxart.main([str(a) for a in argv])
    except SystemExit as e:
        return (e.code, "") if isinstance(e.code, int) else (1, str(e.code))
    return 0, ""


def blob_tile(land):
    """An 8x8 piece: grass in the middle, and in each side or corner band that is land. Pieces drawn this way join
    without a seam, so a map tiled right renders as plain land shapes."""
    band = lambda v: 0 if v < 2 else 2 if v >= 6 else 1  # noqa: E731
    at = {(1, 0): "n", (2, 1): "e", (1, 2): "s", (0, 1): "w", (2, 0): "ne", (2, 2): "se", (0, 2): "sw", (0, 0): "nw"}
    return ["".join("g" if at.get((band(x), band(y))) in (None, *land) else "." for x in range(8)) for y in range(8)]


def blob_sets(corners=True):
    """Every piece a set needs: 47 with corners (a corner only beside two land sides), 16 by the sides alone."""
    out = []
    for sides in itertools.product((0, 1), repeat=4):
        s = {d for d, on in zip("nesw", sides) if on}
        cs = [c for c, (a, b) in pxart.AUTOTILE_CORNERS.items() if a in s and b in s] if corners else []
        for sub in itertools.product((0, 1), repeat=len(cs)):
            out.append(frozenset(s | {c for c, on in zip(cs, sub) if on}))
    return out


def write_set(path, pieces, extra=""):
    text = ["pxart 1", "g #3f8f3f", ""]
    for land in pieces:
        text += [f"@frame shore/{pxart.piece_name(land)}", *blob_tile(land), ""]
    path.write_text("\n".join(text) + extra)
    return path


ISLAND = """# an island in a pond
w water.px

wwwwwwwwww
wwLLLLwwww
wLLLLLLLww
wLLwwLLLww
wLLLLLLwLw
wwwLLwwwww
wwwwwwwwww
"""


@pytest.fixture
def pond(tmp_path):
    (tmp_path / "water.px").write_text("pxart 1\nb #2c5d9e\n\n" + "bbbbbbbb\n" * 8)
    write_set(tmp_path / "tiles.px", blob_sets())
    write_set(tmp_path / "tiles16.px", blob_sets(corners=False))
    (tmp_path / "island.map").write_text(ISLAND)
    return tmp_path


def test_blob_sets_have_47_and_16_pieces():
    assert len(blob_sets()) == 47 and len(set(blob_sets())) == 47
    assert len(blob_sets(corners=False)) == 16


@pytest.mark.parametrize("corners", [True, False])
def test_every_one_of_the_256_neighbourhoods_picks_a_piece_the_set_has(corners):
    have = set(blob_sets(corners))
    for bits in range(256):
        around = {d for i, d in enumerate(DIRS) if bits >> i & 1}
        cells = [[".", ".", "."] for _ in range(3)]
        cells[1][1] = "L"
        for d in around:
            cells[1 + STEP[d][1]][1 + STEP[d][0]] = "L"
        got = pxart.autotile_pick(["".join(r) for r in cells], 1, 1, ["L"], corners, edge_land=False)
        sides = around & {"n", "e", "s", "w"}
        want = sides | ({c for c, (a, b) in pxart.AUTOTILE_CORNERS.items() if c in around and a in sides and b in sides}
                        if corners else set())
        assert got == want and got in have, (bits, sorted(got))


def test_piece_names_read_in_any_order_and_none_is_an_island():
    assert pxart.piece_land("ne-e-n") == frozenset({"n", "e", "ne"})
    assert pxart.piece_name(frozenset({"ne", "e", "n"})) == "n-e-ne"
    assert pxart.piece_land("none") == frozenset()
    assert pxart.piece_land("n-n") is None and pxart.piece_land("north") is None and pxart.piece_land("0") is None


def test_autotile_writes_a_map_that_renders_the_land_shape_seamlessly(pond, capsys):
    assert run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L",
               "-o", pond / "isle.map")[0] == 0
    out = capsys.readouterr().out
    assert "isle.map: 25 land cells from 16 pieces of" in out and "(47 in the set)" in out
    text = (pond / "isle.map").read_text()
    assert text.startswith("# autotiled by: pxart autotile island.map --set tiles.px:shore --land L -o isle.map")
    assert "w water.px" in text and "\nL " not in text  # no cell is inland, so L has no line
    assert run("scene", "--map", pond / "isle.map", "--tile", "8x8", "--scale", 1, "--bg", "transparent",
               "-o", pond / "isle.png")[0] == 0
    img = Image.open(pond / "isle.png").convert("RGBA")
    rows = ISLAND.splitlines()[3:]
    # every pixel of a land cell is grass but for the shore band facing water, and a seam would show as a hole
    # where two land cells meet: check each pair of neighbouring land cells joins with grass across the border
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != "L":
                continue
            assert img.getpixel((x * 8 + 4, y * 8 + 4))[:3] == (0x3f, 0x8f, 0x3f)
            for dx, dy in ((1, 0), (0, 1)):
                if y + dy < len(rows) and x + dx < len(row) and rows[y + dy][x + dx] == "L":
                    a = img.getpixel((x * 8 + 4 + 2 * dx, y * 8 + 4 + 2 * dy))
                    b = img.getpixel((x * 8 + 4 + 6 * dx, y * 8 + 4 + 6 * dy))
                    assert a[:3] == b[:3] == (0x3f, 0x8f, 0x3f), (x, y, dx, dy)
    assert run("check", pond / "isle.map")[0] == 0


def test_a_missing_piece_is_an_error_naming_it_and_its_first_cell(pond, capsys):
    pieces = [p for p in blob_sets() if pxart.piece_name(p) != "n-w-nw"]
    write_set(pond / "tiles.px", pieces)
    code, err = run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L",
                    "-o", pond / "isle.map")
    assert code == 1 and "E_SELECT" in err
    assert "shore/n-w-nw (3 cells, first at cell 7,3, line 7)" in err and "--dry-run" in err
    assert not (pond / "isle.map").exists()


def test_dry_run_lists_every_piece_and_which_are_missing(pond, capsys):
    write_set(pond / "tiles.px", [p for p in blob_sets() if pxart.piece_name(p) != "none"])
    assert run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L",
               "--dry-run")[0] == 1  # the real run would fail
    out = capsys.readouterr().out
    assert "25 land cells need 16 pieces of" in out and "1 missing" in out
    assert "  shore/none: 1 cell, first at cell 8,4 (line 8); missing" in out
    assert "  shore/n-w-nw: 3 cells, first at cell 7,3 (line 7); have" in out
    assert "(dry run; nothing written)" in out and not list(pond.glob("*-tiled.map"))


def test_a_set_with_no_corners_goes_by_the_sides(pond, capsys):
    assert run("autotile", pond / "island.map", "--set", f"{pond / 'tiles16.px'}:shore", "--land", "L",
               "-o", pond / "isle.map")[0] == 0
    out = capsys.readouterr().out
    assert "names no corners" in out and "from 10 pieces" in out
    names = [l.split(":shore/")[1] for l in (pond / "isle.map").read_text().splitlines() if ":shore/" in l]
    assert names and not any(set(n.split("-")) & {"ne", "se", "sw", "nw"} for n in names)


def test_inland_cells_keep_the_land_char(pond, capsys):
    (pond / "big.map").write_text("w water.px\n\nwwwww\nwLLLw\nwLLLw\nwLLLw\nwwwww\n")
    assert run("autotile", pond / "big.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L",
               "-o", pond / "out.map")[0] == 0
    text = (pond / "out.map").read_text()
    rows = text.split("\n\n", 1)[1].split()
    assert rows[2][2] == "L" and "L tiles.px:shore/n-e-s-w-ne-se-sw-nw" in text
    assert all(c != "L" for i, r in enumerate(rows) for j, c in enumerate(r) if (i, j) != (2, 2))


def test_a_set_with_no_inland_piece_leaves_inland_cells_to_the_land_legend(pond, capsys):
    full = frozenset(DIRS)
    write_set(pond / "edges.px", [p for p in blob_sets() if p != full])
    (pond / "big.map").write_text("w water.px\nL water.px\n\nwwwww\nwLLLw\nwLLLw\nwLLLw\nwwwww\n")
    assert run("autotile", pond / "big.map", "--set", f"{pond / 'edges.px'}:shore", "--land", "L",
               "-o", pond / "out.map")[0] == 0
    out = capsys.readouterr().out
    assert "from 8 pieces of" in out and "no inland piece, so inland cells keep L's own legend line" in out
    text = (pond / "out.map").read_text()
    assert "L water.px" in text and text.split("\n\n", 1)[1].split()[2][2] == "L"


def test_edge_water_draws_a_shore_along_the_map_edge(pond, capsys):
    (pond / "all.map").write_text("LL\nLL\n")
    assert run("autotile", pond / "all.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L",
               "-o", pond / "a.map")[0] == 0
    assert "L tiles.px:shore/n-e-s-w-ne-se-sw-nw" in (pond / "a.map").read_text()  # the land runs on
    assert run("autotile", pond / "all.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L", "--edge", "water",
               "-o", pond / "b.map")[0] == 0
    text = (pond / "b.map").read_text()
    for name in ("e-s-se", "s-w-sw", "n-e-ne", "n-w-nw"):
        assert f":shore/{name}\n" in text
    assert "--edge water" in text.splitlines()[0]


def test_out_in_another_folder_moves_the_legend_paths(pond, capsys):
    assert run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L",
               "-o", pond / "isle.map")[0] == 0
    assert run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L",
               "-o", pond / "rooms" / "deep" / "isle.map")[0] == 0
    text = (pond / "rooms" / "deep" / "isle.map").read_text()
    assert "w ../../water.px" in text and "../../tiles.px:shore/" in text
    assert text.startswith("# autotiled by: pxart autotile ../../island.map --set ../../tiles.px:shore")
    for m in ("isle.map", "rooms/deep/isle.map"):
        assert run("scene", "--map", pond / m, "--tile", "8x8", "-o", pond / (m.replace("/", "_") + ".png"))[0] == 0
    a, b = (Image.open(pond / n).convert("RGBA") for n in ("isle.map.png", "rooms_deep_isle.map.png"))
    assert a.tobytes() == b.tobytes()


def test_layers_are_tiled_one_at_a_time(pond, capsys):
    (pond / "two.map").write_text("w water.px\n\nwww\nwLw\nwww\n---\nLL.\n...\n...\n")
    assert run("autotile", pond / "two.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L", "--edge", "water",
               "-o", pond / "out.map")[0] == 0
    text = (pond / "out.map").read_text()
    assert ":shore/none" in text and ":shore/e\n" in text and ":shore/w\n" in text


def test_writing_over_in_is_refused(pond):
    code, err = run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L",
                    "-o", pond / "island.map")
    assert code == 1 and "E_BAD_ARG" in err and "a file of its own" in err
    assert (pond / "island.map").read_text() == ISLAND


def test_bad_sets_and_land(pond, capsys):
    code, err = run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}:shor", "--land", "L",
                    "-o", pond / "o.map")
    assert code == 1 and "E_SELECT" in err and "did you mean 'shore'" in err
    code, err = run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}", "--land", "L",
                    "-o", pond / "o.map")
    assert code == 1 and "E_BAD_ARG" in err and "FILE.px:GROUP" in err
    code, err = run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "Q",
                    "-o", pond / "o.map")
    assert code == 1 and "no cell of" in err
    write_set(pond / "dup.px", blob_sets(), extra="@frame shore/e-n-ne\n" + "\n".join(blob_tile({"n", "e", "ne"})))
    code, err = run("autotile", pond / "island.map", "--set", f"{pond / 'dup.px'}:shore", "--land", "L",
                    "-o", pond / "o.map")
    assert code == 1 and "E_DUP_FRAME" in err and "shore/n-e-ne and shore/e-n-ne" in err


def test_frames_not_named_for_neighbours_are_noted(pond, capsys):
    write_set(pond / "odd.px", blob_sets(), extra="@frame shore/corner\n" + "\n".join(["g" * 8] * 8)
              + "\n\n@frame shore/ne\n" + "\n".join(["g" * 8] * 8) + "\n")
    assert run("autotile", pond / "island.map", "--set", f"{pond / 'odd.px'}:shore", "--land", "L",
               "-o", pond / "o.map")[0] == 0
    out = capsys.readouterr().out
    assert "1 frame not named for its land neighbours, never picked: shore/corner" in out
    assert "never picked, since a corner counts only when both its sides are land: shore/ne" in out


def test_dry_run_with_every_piece_exits_0_and_o_defaults_to_in_tiled(pond, capsys):
    assert run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L", "--dry-run")[0] == 0
    assert "would write" in capsys.readouterr().out and not (pond / "island-tiled.map").exists()
    assert run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L")[0] == 0
    assert (pond / "island-tiled.map").read_text().startswith("# autotiled by: ")
    # its own output again: written over, since autotile made it
    assert run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L")[0] == 0


def test_an_out_autotile_did_not_write_is_kept_unless_replace(pond, capsys):
    (pond / "hand.map").write_text("w water.px\n\nww\n")
    code, err = run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L",
                    "-o", pond / "hand.map")
    assert code == 1 and "--replace" in err and (pond / "hand.map").read_text() == "w water.px\n\nww\n"
    assert run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L",
               "-o", pond / "hand.map", "--replace")[0] == 0


def test_its_own_output_as_in_points_back_to_the_source(pond, capsys):
    assert run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L",
               "-o", pond / "rooms" / "isle.map")[0] == 0
    code, err = run("autotile", pond / "rooms" / "isle.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L",
                    "-o", pond / "again.map")
    assert code == 1 and "autotile's own output" in err and "island.map" in err


def test_a_set_with_no_pieces_is_an_error(pond, capsys):
    (pond / "caps.px").write_text("pxart 1\ng #00ff00\n\n@frame shore/N-E\ngg\ngg\n")
    code, err = run("autotile", pond / "island.map", "--set", f"{pond / 'caps.px'}:shore", "--land", "L", "--dry-run")
    assert code == 1 and "E_SELECT" in err and "lowercase" in err


def test_a_char_with_no_legend_line_is_a_warning(pond, capsys):
    (pond / "bare.map").write_text("~~~\n~L~\n~~~\n")
    assert run("autotile", pond / "bare.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L",
               "-o", pond / "o.map")[0] == 0
    out = capsys.readouterr().out
    assert "WARNING: " in out and "draws '~' with no legend line" in out


def test_header_quotes_what_needs_it_and_points_back(pond, capsys):
    (pond / "my h.map").write_text(ISLAND)
    assert run("autotile", pond / "my h.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L",
               "-o", pond / "out dir" / "isle.map")[0] == 0
    head = (pond / "out dir" / "isle.map").read_text().splitlines()[0]
    assert "pxart autotile '../my h.map' --set ../tiles.px:shore --land L -o isle.map" in head
    code, err = run("autotile", pond / "out dir" / "isle.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L")
    assert code == 1 and err.endswith("my h.map")


def test_a_stray_corner_frame_keeps_a_16_piece_set_by_sides(pond, capsys):
    write_set(pond / "t16.px", blob_sets(corners=False), extra="@frame shore/ne\n" + "\n".join(["g" * 8] * 8) + "\n")
    assert run("autotile", pond / "island.map", "--set", f"{pond / 't16.px'}:shore", "--land", "L",
               "-o", pond / "o.map")[0] == 0
    out = capsys.readouterr().out
    assert "names no corners" in out and "never picked" in out


def test_two_land_chars_are_one_land(pond, capsys):
    (pond / "two.map").write_text("w water.px\n\nwwww\nwLGw\nwwww\n")
    assert run("autotile", pond / "two.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L,G",
               "-o", pond / "o.map")[0] == 0
    rows = (pond / "o.map").read_text().split("\n\n", 1)[1].split()
    text = (pond / "o.map").read_text()
    assert f"{rows[1][1]} tiles.px:shore/e" in text and f"{rows[1][2]} tiles.px:shore/w" in text


def test_a_short_row_ends_in_water(pond, capsys):
    (pond / "rag.map").write_text("LLL\nL\n")
    assert run("autotile", pond / "rag.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L",
               "-o", pond / "o.map")[0] == 0
    text = (pond / "o.map").read_text()
    rows = text.split("\n")[-3:-1]
    # the cell under the top row's middle is past the short row's end: water, so the middle has no land south
    assert f"{rows[0][1]} tiles.px:shore/n-e-w-ne-nw" in text


def test_a_repeated_legend_line_is_left_out_when_paths_move(pond, capsys):
    (pond / "dup.map").write_text("w nothing.px\nw water.px\n\nwww\nwLw\nwww\n")
    assert run("autotile", pond / "dup.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L",
               "-o", pond / "sub" / "o.map")[0] == 0
    assert "is left out" in capsys.readouterr().out
    assert "nothing.px" not in (pond / "sub" / "o.map").read_text()
    assert run("check", pond / "sub" / "o.map")[0] == 0


def test_set_variant_and_non_map_in_are_errors(pond, capsys):
    code, err = run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}:shore%night", "--land", "L")
    assert code == 1 and "takes no %variant" in err
    code, err = run("autotile", pond / "tiles.px", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L")
    assert code == 1 and "a .map file" in err


def test_dry_run_with_missing_pieces_says_it_would_fail(pond, capsys):
    write_set(pond / "tiles.px", [p for p in blob_sets() if pxart.piece_name(p) != "none"])
    assert run("autotile", pond / "island.map", "--set", f"{pond / 'tiles.px'}:shore", "--land", "L", "--dry-run")[0] == 1
    out = capsys.readouterr().out
    assert "would fail: 1 piece missing (dry run; nothing written)" in out and "would write" not in out
