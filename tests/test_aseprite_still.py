"""export --aseprite marks a @still frame "data": "still" (PX-45): Aseprite's JSON gives every frame a duration, so
the mark is how a loader tells a tile or an icon from a frame meant to show for that long."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pxart  # noqa: E402

SRC = """pxart 1
k #000000
@anim walk ms=120 repeat=2
@still ui

@frame walk/0
k.
@frame walk/1
.k
@frame ui/heart
kk
@frame ui/star ms=300
k.
@frame grass
.k
"""


def frames(tmp_path, text, *sel):
    (tmp_path / "a.px").write_text(text)
    assert pxart.main(["export", *(sel or [str(tmp_path / "a.px")]), "--aseprite", str(tmp_path / "a.json")]) in (0, None)
    data = json.loads((tmp_path / "a.json").read_text())
    return {f["filename"]: f for f in data["frames"]}, data["meta"]["frameTags"]


def test_a_still_frame_is_marked_and_keeps_its_duration(tmp_path):
    got, tags = frames(tmp_path, SRC)
    assert {k: (f["duration"], f.get("data")) for k, f in got.items()} == {
        "walk/0": (120, None), "walk/1": (120, None), "ui/heart": (100, "still"), "ui/star": (300, "still"),
        "grass": (100, "still")}  # a top-level frame is in no animation either
    assert [t["name"] for t in tags] == ["walk"] and tags[0]["repeat"] == "2"


def test_still_star_marks_every_frame(tmp_path):
    got, tags = frames(tmp_path, "pxart 1\nk #000000\n@still *\n\n@frame a\nk\n@frame b/0\nk\n")
    assert all(f.get("data") == "still" for f in got.values()) and tags == []


def test_no_still_frames_no_data_field(tmp_path):
    got, _ = frames(tmp_path, "pxart 1\nk #000000\n\n@frame w/0\nk\n@frame w/1\nk\n")
    assert not any("data" in f for f in got.values())


def test_a_selection_several_files_prefix_and_a_variant_mark_the_right_frames(tmp_path):
    """PR #59 review 2: the marks follow the frames exported, however they're picked, as the tags do."""
    (tmp_path / "a.px").write_text(SRC.replace("k #000000\n", "k #000000\n@variant night\nk #000010\n"))
    (tmp_path / "b.px").write_text("pxart 1\nk #000000\n@variant night\nk #000010\n@still ui\n\n@frame ui/coin\nk\n@frame run/0\nk\n@frame run/1\nk\n")
    out = tmp_path / "x.json"
    assert pxart.main(["export", f"{tmp_path / 'a.px'}:ui,walk", f"{tmp_path / 'b.px'}%night", "--prefix-file",
                       "--aseprite", str(out)]) in (0, None)
    data = json.loads(out.read_text())
    got = {f["filename"]: f.get("data") for f in data["frames"]}
    assert got == {"a/walk/0": None, "a/walk/1": None, "a/ui/heart": "still", "a/ui/star": "still",
                   "b/ui/coin": "still", "b/run/0": None, "b/run/1": None}
    names = [f["filename"] for f in data["frames"]]
    for t in data["meta"]["frameTags"]:  # every tagged frame is unmarked, every marked frame untagged
        assert all(got[n] is None for n in names[t["from"]:t["to"] + 1])
    assert sorted(t["name"] for t in data["meta"]["frameTags"]) == ["a/walk", "b/run"]
