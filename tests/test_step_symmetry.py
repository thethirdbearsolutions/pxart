"""anim's step figure (PX-14): a walk's two steps compared, so a limp (one leg moving far more than the other) shows
as a number, where the per-frame counts alone pass it."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pxart  # noqa: E402

HEAD = """pxart 1
k #000000
o #ff8800
l #3355ff
"""

BODY = ["........", "..kkkk..", ".kooook.", ".kooook.", "..kkkk.."]

# legs, 4 rows under the body, seen from the front: a left stride, passing, the right stride (its mirror), passing
CONTACT_L = ["..l..l..", ".l....l.", "l.....l.", "l......l"]
PASSING = ["...ll...", "...ll...", "...ll...", "...ll..."]
CONTACT_R = [r[::-1] for r in CONTACT_L]
SHUFFLE = ["...ll...", "..l..l..", "..l..l..", "..l..l.."]  # the short, stiff step of a limp

def walk(*legs, anim=""):
    out = HEAD + anim + "\n"
    for i, lg in enumerate(legs):
        out += f"@frame walk/{i}\n" + "\n".join(BODY + lg) + "\n"
    return out


def run(tmp_path, capsys, text, sel="walk"):
    p = tmp_path / "w.px"
    p.write_text(text)
    pxart.main(["anim", f"{p}:{sel}"])
    return capsys.readouterr().out


def steps_line(out):
    return [l.strip() for l in out.splitlines() if l.strip().startswith("steps:")]


def test_even_walk_matches_mirrored(tmp_path, capsys):
    out = run(tmp_path, capsys, walk(CONTACT_L, PASSING, CONTACT_R, PASSING))
    assert steps_line(out) == ["steps: 2-3 against 0-1, mirrored: 0px differ (0%)"]


def test_limp_is_flagged_by_its_number(tmp_path, capsys):
    # every frame still 'moves' in the per-frame counts, but the second stride is a shuffle
    out = run(tmp_path, capsys, walk(CONTACT_L, PASSING, SHUFFLE, PASSING))
    (line,) = steps_line(out)
    assert line.startswith("steps: 2-3 against 0-1, ")
    n = int(line.split(": ")[2].split("px")[0])
    assert n >= 8, line
    assert line.endswith("2 against 0"), line
    assert all(" then 0px" not in l for l in out.splitlines() if " vs " in l)  # the per-frame counts all move


def test_side_view_compares_as_drawn(tmp_path, capsys):
    side = [r.replace("l", "o") for r in CONTACT_L]  # near and far legs trade colours, the shape stays
    out = run(tmp_path, capsys, walk(CONTACT_L, PASSING, side, PASSING))  # unnamed: the frames decide
    assert steps_line(out) == ["steps: 2-3 against 0-1, as drawn: 0px differ (0%)"]


def test_side_view_by_its_name_even_when_mirroring_fits(tmp_path, capsys):
    # a symmetric stride fits mirrored and as drawn alike; walk/right says side, and frames named after poses
    # (down, up) don't make it a front view
    text = walk(CONTACT_L, PASSING, CONTACT_R, PASSING).replace("walk/", "walk/right/")
    for i, pose in enumerate(["down", "pass1", "up", "pass2"]):
        text = text.replace(f"@frame walk/right/{i}\n", f"@frame walk/right/{pose}\n")
    (line,) = steps_line(run(tmp_path, capsys, text, "walk/right"))
    assert line.startswith("steps: up,pass2 against down,pass1, as drawn: "), line


def test_off_centre_sprite_mirrors_about_itself(tmp_path, capsys):
    pad = lambda legs: ["...." + r for r in BODY + legs]  # noqa: E731  the sprite drawn 4px right of the middle
    text = HEAD + "\n" + "".join(f"@frame walk/down/{i}\n" + "\n".join(r + "...." * 0 for r in pad(lg)) + "\n"
                                 for i, lg in enumerate([CONTACT_L, PASSING, CONTACT_R, PASSING]))
    assert steps_line(run(tmp_path, capsys, text, "walk/down")) == ["steps: 2-3 against 0-1, mirrored: 0px differ (0%)"]


def test_mirrors_about_the_pivot(tmp_path, capsys):
    # frame 1 is wider on one side (a prop at its right edge); pivots line the frames up, and the mirror turns on them
    frames = [BODY + lg for lg in (CONTACT_L, PASSING, CONTACT_R, PASSING)]
    frames[1] = [r + "......." + ("k" if n == len(frames[1]) - 1 else ".") for n, r in enumerate(frames[1])]
    text = HEAD + "@anim walk/down pivot=4,8\n\n" + "".join(
        f"@frame walk/down/{i}\n" + "\n".join(rows) + "\n" for i, rows in enumerate(frames))
    (line,) = steps_line(run(tmp_path, capsys, text, "walk/down"))
    assert line.startswith("steps: 2-3 against 0-1, mirrored: 1px differ"), line


def test_a_walk_over_a_still_shadow_gets_steps(tmp_path, capsys):
    # the shadow row never changes, so no row of legs is 'still' to tell a walk by: the name says it is one
    text = (HEAD + "s #00000055\n\n" +
            "".join(f"@frame walk/{i}\n" + "\n".join(BODY + lg + ["..ssss.."]) + "\n"
                    for i, lg in enumerate([CONTACT_L, PASSING, SHUFFLE, PASSING])))
    (line,) = steps_line(run(tmp_path, capsys, text))
    assert int(line.split(": ")[2].split("px")[0]) >= 8, line


def test_empty_first_half_gets_no_steps(tmp_path, capsys):
    blank = ["........"] * 8
    text = HEAD + "\n" + "".join(f"@frame walk/{i}\n" + "\n".join(rows) + "\n"
                                 for i, rows in enumerate([blank, blank, BODY + CONTACT_L, BODY + PASSING]))
    assert not steps_line(run(tmp_path, capsys, text))


def test_a_bob_does_not_count(tmp_path, capsys):
    text = walk(CONTACT_L, PASSING, CONTACT_R, PASSING)
    p = tmp_path / "w.px"
    p.write_text(text)
    pxart.main(["shift", f"{p}:walk/2", "0,-1"])
    capsys.readouterr()
    pxart.main(["anim", f"{p}:walk"])
    assert "steps: 2-3 against 0-1, mirrored: 0px differ (0%)" in capsys.readouterr().out


def test_no_steps_for_odd_short_idle_or_play_once(tmp_path, capsys):
    assert not steps_line(run(tmp_path, capsys, walk(CONTACT_L, PASSING, CONTACT_R)))  # odd
    assert not steps_line(run(tmp_path, capsys, walk(CONTACT_L, PASSING)))  # 2 frames: no halves to compare
    assert not steps_line(run(tmp_path, capsys, walk(CONTACT_L, PASSING, CONTACT_R, SHUFFLE,
                                                     anim="@anim walk repeat=1")))  # plays once: not a cycle
    assert not steps_line(run(tmp_path, capsys, walk(CONTACT_L, PASSING, CONTACT_R, SHUFFLE,
                                                     anim="@anim walk direction=pingpong")))
    # an idle: the legs keep their shape in every frame
    idle = HEAD + "\n" + "".join(f"@frame idle/{i}\n" + "\n".join(BODY[i % 2:] + BODY[:i % 2] + CONTACT_L) + "\n"
                                 for i in range(4))
    assert not steps_line(run(tmp_path, capsys, idle, "idle"))


def test_only_a_gait_gets_steps(tmp_path, capsys):
    fly = walk(CONTACT_L, PASSING, SHUFFLE, PASSING).replace("walk/", "fly/")
    assert not steps_line(run(tmp_path, capsys, fly, "fly"))
    run_ = walk(CONTACT_L, PASSING, SHUFFLE, PASSING).replace("walk/", "hero_run/")
    assert steps_line(run(tmp_path, capsys, run_, "hero_run"))
    assert not any(pxart.GAIT.search(g) for g in ["rerun", "crawl", "runes", "runway", "sneakers", "limpet", "walker"])
    assert all(pxart.GAIT.search(g) for g in ["walk/down", "Walk", "hero-run/left", "walk_cave/right", "sneak",
                                              "running", "walks", "walk2", "limping/left"])


def test_part_of_a_group_gets_no_steps(tmp_path, capsys):
    out = run(tmp_path, capsys, walk(CONTACT_L, PASSING, CONTACT_R, SHUFFLE, PASSING, CONTACT_L), "walk/0")
    assert not steps_line(out)


def test_reverse_names_frames_as_played(tmp_path, capsys):
    out = run(tmp_path, capsys, walk(CONTACT_L, PASSING, CONTACT_R, SHUFFLE, anim="@anim walk direction=reverse"))
    (line,) = steps_line(out)
    assert line.startswith("steps: 1,0 against 3,2, ")


def test_example_walk_is_even():
    import subprocess
    out = subprocess.run([sys.executable, str(ROOT / "pxart.py"), "anim", "hero.px:walk/down"],
                         cwd=ROOT / "examples" / "02-animation", capture_output=True, text=True).stdout
    assert "  steps: 4-7 against 0-3, mirrored: 27px differ (2%); worst 8px, 6 against 2" in out.splitlines()


def test_facing_comes_from_the_id_when_it_names_one():
    assert pxart.facing_of("walk/down") == "front" and pxart.facing_of("hero/Up/walk") == "front"
    assert pxart.facing_of("walk/right") == "side" and pxart.facing_of("walk/west") == "side"
    assert pxart.facing_of("walk") is None and pxart.facing_of("walkdown") is None and pxart.facing_of("walk/w") is None


def test_lopsided_front_view_stays_mirrored(tmp_path, capsys):
    # a bag on one hip: mirrored, every pair differs by the bag; as drawn would fit better and hide the limp
    bag = lambda legs: [r[:7] + "o" if 1 <= n <= 3 else r for n, r in enumerate(BODY)] + legs  # noqa: E731
    text = HEAD + "\n" + "".join(f"@frame walk/down/{i}\n" + "\n".join(bag(lg)) + "\n"
                                 for i, lg in enumerate([CONTACT_L, PASSING, CONTACT_R, PASSING]))
    even = steps_line(run(tmp_path, capsys, text, "walk/down"))
    limp = steps_line(run(tmp_path, capsys, text.replace("\n".join(bag(CONTACT_R)), "\n".join(bag(SHUFFLE))),
                          "walk/down"))
    assert even[0].startswith("steps: 2-3 against 0-1, mirrored: ") and limp[0].startswith("steps: 2-3 against 0-1, mirrored: ")
    n = lambda line: int(line.split(": ")[2].split("px")[0])  # noqa: E731
    assert n(limp[0]) > n(even[0]), (even, limp)
