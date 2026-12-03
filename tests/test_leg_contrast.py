"""anim's contrast figure (PX-12): legs that cross in nearly one shade read low, so a run that moved pixels but can't
be seen reads as a number. A figure only, with no note: no labelled set of runs has measured a threshold yet."""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pxart  # noqa: E402
from PIL import Image  # noqa: E402

BODY = ["........", "..kkkk..", ".kooook.", ".kooook.", "..kkkk.."]
A = ["...ab...", "...ab...", "...ab...", "..a..b.."]  # near leg a and far leg b side by side,
B = ["...ba...", "...ba...", "...ba...", "..b..a.."]  # then swapped: each crosses where the other was


def run_text(tmp_path, capsys, pal):
    p = tmp_path / "r.px"
    p.write_text("pxart 1\nk #000000\no #ff8800\n" + pal + "\n" + "".join(
        f"@frame run/{i}\n" + "\n".join(BODY + legs) + "\n" for i, legs in enumerate([A, B, A, B])))
    pxart.main(["anim", f"{p}:run"])
    return [int(m.group(1)) for m in re.finditer(r"\(over drawn: \d+px, contrast (\d+)/255\)", capsys.readouterr().out)]


def test_same_shade_legs_read_low_and_contrasting_legs_high(tmp_path, capsys):
    raccoon = run_text(tmp_path, capsys, "a #5a5a5a\nb #606060\n")  # near and far leg nearly one grey
    fox = run_text(tmp_path, capsys, "a #f0f0f0\nb #303030\n")      # near leg light, far leg dark
    assert raccoon and fox and len(raccoon) == len(fox)
    assert max(raccoon) <= 10 < 100 <= min(fox), (raccoon, fox)


def test_every_frame_line_ends_with_it(tmp_path, capsys):
    p = tmp_path / "r.px"
    p.write_text("pxart 1\nk #000000\no #ff8800\na #5a5a5a\nb #f0f0f0\n\n" + "".join(
        f"@frame run/{i}\n" + "\n".join(BODY + legs) + "\n" for i, legs in enumerate([A, B])))
    pxart.main(["anim", f"{p}:run"])
    lines = [l for l in capsys.readouterr().out.splitlines() if " vs " in l]
    assert len(lines) == 2 and all(re.search(r" \(over drawn: \d+px, contrast \d+/255\)$", l) for l in lines)


def img(rows, pal):
    im = Image.new("RGBA", (len(rows[0]), len(rows)), (0, 0, 0, 0))
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            if c != ".":
                im.putpixel((x, y), pal[c])
    return im


def test_over_drawn_unit():
    pal = {"w": (255, 255, 255, 255), "k": (0, 0, 0, 255), "g": (128, 128, 128, 255), "h": (255, 255, 255, 128)}
    base = img(["kkk", "kkk"], pal)
    assert pxart.over_drawn(base, img(["kwk", "kkk"], pal)) == (1, 255)  # black to white: the full step
    assert pxart.over_drawn(base, img(["kgk", "kkk"], pal)) == (1, round(0.2126 * 128 + 0.7152 * 128 + 0.0722 * 128))
    assert pxart.over_drawn(base, base) is None                          # nothing moved
    assert pxart.over_drawn(Image.new("RGBA", (3, 2)), img(["...", ".w."], pal)) is None  # onto the backdrop only
    assert pxart.over_drawn(img(["kk"], pal), img(["kh"], pal)) == (1, round(255 * 128 / 255))  # alpha weighs luma
