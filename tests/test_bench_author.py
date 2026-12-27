"""bench/author/run.py: the fault counts the authoring bench reports, on hand-made PNGs."""
import importlib.util
import json
import pathlib

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("bench_author", ROOT / "bench" / "author" / "run.py")
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)
BRIEFS = bench.load_briefs()["briefs"]

K, P, B, T = (0x2B, 0x1D, 0x32, 255), (0x4A, 0x4A, 0x58, 255), (0x6E, 0x4A, 0x2F, 255), (0x3A, 0x6E, 0xA5, 255)


def walker(legs, tmp, name, colour=None):
    """A 24x32 frame: a body, and two legs whose feet stand at the x positions in `legs`."""
    im = Image.new("RGBA", (24, 32), (0, 0, 0, 0))
    for y in range(4, 22):
        for x in range(9, 15):
            im.putpixel((x, y), T)
    for i, fx in enumerate(legs):
        for y in range(22, 32):
            im.putpixel((fx, y), colour or (P if i == 0 else B))
    path = tmp / name
    im.save(path)
    return path


def walk_files(tmp, poses, **kw):
    return {f"walk_{i}.png": walker(p, tmp, f"walk_{i}.png", **kw) for i, p in enumerate(poses)}


def test_a_walk_that_strides_has_no_faults(tmp_path):
    files = walk_files(tmp_path, [(8, 15), (11, 12), (15, 8), (12, 11)])
    assert set(bench.faults_for(BRIEFS["walk"], files).values()) == {0}


def test_identical_frames_and_a_shuffle(tmp_path):
    files = walk_files(tmp_path, [(10, 13), (10, 13), (10, 13), (10, 14)])
    f = bench.faults_for(BRIEFS["walk"], files)
    assert f["identical"] == 2  # 0->1, 1->2 (3->0 and 2->3 differ)
    assert f["shuffle"] == 0  # the feet change in 2 of the 4 steps
    still = walk_files(tmp_path, [(10, 13)] * 4)
    f = bench.faults_for(BRIEFS["walk"], still)
    assert (f["identical"], f["shuffle"]) == (4, 1)


def test_the_second_stride_repeating_the_first(tmp_path):
    # the legs move, but frame 2 is frame 0 again, colours and all: the other leg never leads
    files = walk_files(tmp_path, [(8, 15), (11, 12), (8, 15), (12, 11)])
    f = bench.faults_for(BRIEFS["walk"], files)
    assert f["same_stride"] == 1 and f["shuffle"] == 0
    # legs swapped (same silhouette, other colours) are a real stride
    swapped = walk_files(tmp_path, [(8, 15), (11, 12), (15, 8), (12, 11)])
    assert bench.faults_for(BRIEFS["walk"], swapped)["same_stride"] == 0
    # both legs one colour: swapped, they look the same, so a viewer can't tell which leads
    one_colour = walk_files(tmp_path, [(8, 15), (11, 12), (15, 8), (12, 11)], colour=P)
    assert bench.faults_for(BRIEFS["walk"], one_colour)["same_stride"] == 2
    # a copy with a pixel or two touched still repeats the stride
    files = walk_files(tmp_path, [(8, 15), (11, 12), (8, 15), (12, 11)])
    im = Image.open(files["walk_2.png"]).convert("RGBA")
    im.putpixel((8, 31), B)
    im.putpixel((15, 31), P)
    im.save(files["walk_2.png"])
    assert bench.faults_for(BRIEFS["walk"], files)["same_stride"] == 1


def test_off_palette_half_alpha_size_and_missing(tmp_path):
    files = walk_files(tmp_path, [(8, 15), (11, 12), (15, 8), (12, 11)])
    im = Image.open(files["walk_1.png"]).convert("RGBA")
    im.putpixel((0, 0), (255, 0, 0, 255))
    im.putpixel((1, 0), (0x2B, 0x1D, 0x32, 128))
    im.save(files["walk_1.png"])
    Image.new("RGBA", (24, 30)).save(files["walk_2.png"])
    files["walk_3.png"] = None
    f = bench.faults_for(BRIEFS["walk"], files)
    assert (f["off_palette"], f["half_alpha"], f["size"], f["missing"]) == (1, 1, 1, 1)


def lamp(tmp, name, glass):
    pal = BRIEFS["lamp"]["palettes"]
    im = Image.new("RGBA", (16, 32), (0, 0, 0, 0))
    post = bench.hexrgb(pal["night" if "night" in name else "day"]["m"]) + (255,)
    for y in range(8, 32):
        im.putpixel((8, y), post)
    for y in range(2, 7):
        for x in range(6, 11):
            im.putpixel((x, y), bench.hexrgb(glass) + (255,))
    im.save(tmp / name)
    return tmp / name


def test_a_lamp_darkened_at_night_is_unlit(tmp_path):
    lit = {"lamp_day.png": lamp(tmp_path, "lamp_day.png", "#ffd75e"),
           "lamp_night.png": lamp(tmp_path, "lamp_night.png", "#ffd75e")}
    assert bench.faults_for(BRIEFS["lamp"], lit)["unlit"] == 0
    dark = dict(lit, **{"lamp_night.png": lamp(tmp_path, "lamp_night.png", "#4a5468")})
    f = bench.faults_for(BRIEFS["lamp"], dark)
    assert f["unlit"] == 1 and f["off_palette"] == 0  # the night glass is a night colour, just not lit


def test_the_night_image_is_held_to_the_night_palette(tmp_path):
    files = {"lamp_day.png": lamp(tmp_path, "lamp_day.png", "#ffd75e"),
             "lamp_night.png": lamp(tmp_path, "lamp_night.png", "#c9dbe3")}  # the day glass at night
    assert bench.faults_for(BRIEFS["lamp"], files)["off_palette"] == 1


def test_prepare_score_report_end_to_end(tmp_path):
    out = tmp_path / "run"
    bench.main(["prepare", "--out", str(out), "--briefs", "walk", "--arms", "pxart,python", "--runs", "1",
                "--seed", "t"])
    sessions = json.loads((out / "sessions.json").read_text())
    assert len(sessions) == 2
    for sid, s in sessions.items():
        prompt = (out / "sessions" / sid / "PROMPT.md").read_text()
        assert "out/walk_3.png" in prompt and "#2b1d32" in prompt
        assert ("pxart help DRAWING" in prompt) == (s["arm"] == "pxart")
        assert sid not in prompt and s["arm"] not in sid
        walk_files(out / "sessions" / sid / "work" / "out", [(8, 15), (11, 12), (15, 8), (12, 11)])
    bench.main(["score", str(out)])
    manifest = json.loads((out / "review" / "walk.manifest.json").read_text())["items"]
    assert len(manifest) == 4  # 2 sessions x 2 copies
    pack_paths = [str(p.relative_to(out / "review" / "walk")) for p in (out / "review" / "walk").rglob("*")]
    assert not any(a in p for p in pack_paths for a in ("pxart", "python", *sessions))
    reviewers = tmp_path / "run.reviewers"
    assert sorted(p.name for p in reviewers.iterdir()) == ["walk-1", "walk-2"]
    assert not list(reviewers.rglob("*.json"))  # no manifest where a reviewer can see it
    for r in (1, 2):  # each reviewer gets one copy of each render
        ids = sorted(p.name for p in (reviewers / f"walk-{r}").iterdir() if p.is_dir())
        assert ids == sorted(i for i, it in manifest.items() if it["copy"] == r)
        assert (reviewers / f"walk-{r}" / "REVIEW.md").exists()
        (reviewers / f"walk-{r}" / "verdicts.json").write_text(json.dumps({i: {"verdict": 3 + (r == 2)} for i in ids}))
    bench.main(["report", str(out)])
    results = (out / "results.md").read_text()
    assert "| walk | 3.50 (1 run) | 3.50 (1 run) |" in results
    assert "the same score on 0 of 2 renders (0%), within 1 point on 2 (100%)" in results


def test_operator_mistakes(tmp_path, capsys):
    import pytest
    out = tmp_path / "run"
    with pytest.raises(SystemExit, match="at least 1"):
        bench.main(["prepare", "--out", str(out), "--runs", "0"])
    with pytest.raises(SystemExit, match="no sessions.json"):
        bench.main(["score", str(tmp_path / "nothing")])
    bench.main(["prepare", "--out", str(out), "--briefs", "walk, lamp", "--arms", "python", "--runs", "1"])
    with pytest.raises(SystemExit, match="isn't empty"):
        bench.main(["prepare", "--out", str(out)])
    with pytest.raises(SystemExit, match="run `score` first"):
        bench.main(["report", str(out)])
    bench.main(["score", str(out)])  # nothing drawn
    assert capsys.readouterr().out.count("is missing") == 2
    sessions = json.loads((out / "sessions.json").read_text())
    sid = next(k for k, v in sessions.items() if v["brief"] == "walk")
    walk_files(out / "sessions" / sid / "work" / "out", [(8, 15), (11, 12), (15, 8), (12, 11)])
    with pytest.raises(SystemExit, match="renders changed"):
        bench.main(["score", str(out)])
    reviewers = tmp_path / "run.reviewers"
    ids = [sorted(p.name for p in (reviewers / f"lamp-{r}").iterdir() if p.is_dir()) for r in (1, 2)]
    (reviewers / "lamp-1" / "verdicts.json").write_text(json.dumps({ids[0][0]: 9, "zzz": 3}))
    (reviewers / "lamp-2" / "verdicts.json").write_text(json.dumps({ids[1][0]: "4/5"}))
    bench.main(["report", str(out)])
    results = (out / "results.md").read_text()
    assert "9 isn't a score from 1 to 5" in results and "'4/5' isn't a score" in results
    assert "1 id(s) not in the pack" in results and "walk, reviewer 2: no verdicts" in results
    assert "| lamp | python | 1 | 1 | 0 | 0 | 0 | n/a | n/a | n/a | 0 | n/a | 0 | 1 |" in results


def test_a_slid_or_bobbing_pose_is_still_a_shuffle(tmp_path):
    # one pose, slid 1-2 px or bobbed 1 px from frame to frame: the feet never change shape
    frames = {}
    for i, (dx, dy) in enumerate([(0, 0), (1, 0), (2, 0), (0, -1)]):
        im = Image.new("RGBA", (24, 32), (0, 0, 0, 0))
        for y in range(4, 22):
            for x in range(9, 15):
                im.putpixel((x + dx, y + dy), T)
        for fx, c in ((9, P), (14, B)):
            for y in range(22, 31):
                im.putpixel((fx + dx, y + dy), c)
        frames[f"walk_{i}.png"] = tmp_path / f"walk_{i}.png"
        im.save(frames[f"walk_{i}.png"])
    assert bench.faults_for(BRIEFS["walk"], frames)["shuffle"] == 1


def test_tile_holes_and_slime_repeats(tmp_path):
    g = bench.hexrgb("#3f8a3a") + (255,)
    im = Image.new("RGBA", (16, 16), g)
    im.putpixel((5, 5), (0, 0, 0, 0))
    im.save(tmp_path / "grass.png")
    assert bench.faults_for(BRIEFS["grass"], {"grass.png": tmp_path / "grass.png"})["holes"] == 1
    k = bench.hexrgb("#1d2b22") + (255,)
    files = {}
    for i, w in enumerate([6, 6, 8, 10]):
        im = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        for x in range(8 - w // 2, 8 + w // 2):
            im.putpixel((x, 15), k)
        files[f"slime_{i}.png"] = tmp_path / f"slime_{i}.png"
        im.save(files[f"slime_{i}.png"])
    f = bench.faults_for(BRIEFS["slime"], files)
    assert f["identical"] == 1 and f["shuffle"] == 0 and f["same_stride"] == 0


def test_px_check_off_arm_and_non_ascii_keys(tmp_path):
    work = tmp_path / "work"
    (work / "out").mkdir(parents=True)
    (work / "ok.px").write_text("# caf\u00e9: a comment may be anything\nk #000000\nkk\n", encoding="utf-8")
    (work / "bad.px").write_text("\u00e9 #000000\n\u00e9\u00e9\n", encoding="utf-8")
    assert bench.px_check(work) == (2, 1, 1)  # the non-ASCII key fails check; the comment is fine
    out = tmp_path / "run"
    bench.main(["prepare", "--out", str(out), "--briefs", "chest", "--arms", "pxart,python", "--runs", "1"])
    sessions = json.loads((out / "sessions.json").read_text())
    for sid, s in sessions.items():
        if s["arm"] == "python":  # a plain run that wrote .px anyway
            (out / "sessions" / sid / "work" / "chest.px").write_text("k #2b1d32\nk\n")
    bench.main(["score", str(out)])
    import csv
    rows = {r["arm"]: r for r in csv.DictReader(open(out / "faults.csv"))}
    assert rows["pxart"]["off_arm"] == "1" and rows["python"]["off_arm"] == "1"  # pxart drew no .px; python did


def test_each_session_gets_its_own_temp_folder(tmp_path):
    # a stand-in runner: it notes the TMPDIR it was given, saves a preview under a common name there, then delivers
    out = tmp_path / "run"
    bench.main(["prepare", "--out", str(out), "--briefs", "walk", "--arms", "pxart,python", "--runs", "1",
                "--seed", "t"])
    runner = tmp_path / "runner.py"
    runner.write_text(
        "import os, pathlib, shutil, sys\n"
        "sys.stdin.read()\n"
        "tmp = pathlib.Path(os.environ['TMPDIR'])\n"
        "assert os.environ['TMP'] == os.environ['TEMP'] == str(tmp) and tmp.is_dir()\n"
        "(tmp / 'preview.png').write_text(os.getcwd())\n"
        "pathlib.Path('tmpdir.txt').write_text(str(tmp))\n"
        f"src = pathlib.Path({str(tmp_path / 'walk')!r})\n"
        "if pathlib.Path('out').is_dir():\n"
        "    for p in src.iterdir():\n"
        "        shutil.copy(p, pathlib.Path('out') / p.name)\n"
        "else:\n"
        "    pathlib.Path('verdicts.json').write_text('{}')\n")
    (tmp_path / "walk").mkdir()
    walk_files(tmp_path / "walk", [(8, 15), (11, 12), (15, 8), (12, 11)])
    import sys
    cmd = f"{sys.executable} {runner}"
    bench.main(["draw", str(out), "--runner", cmd, "--jobs", "2"])
    seen = []
    for sid in json.loads((out / "sessions.json").read_text()):
        work = out / "sessions" / sid / "work"
        tmp = pathlib.Path((work / "tmpdir.txt").read_text())
        assert tmp == (work / "tmp").resolve()  # inside the session's own folder
        assert (tmp / "preview.png").read_text() == str(work.resolve())  # nobody else's preview over it
        seen.append(tmp)
        assert "never in /tmp" in (out / "sessions" / sid / "PROMPT.md").read_text()
    assert len(set(seen)) == 2
    bench.main(["score", str(out)])
    bench.main(["judge", str(out), "--runner", cmd, "--jobs", "2"])
    reviewers = tmp_path / "run.reviewers"
    for r in (1, 2):
        tmp = pathlib.Path((reviewers / f"walk-{r}" / "tmpdir.txt").read_text())
        assert tmp == (reviewers / f"walk-{r}.tmp").resolve()  # beside the reviewer's folder, not among its renders
        assert not (reviewers / f"walk-{r}" / "tmp").exists()


def test_drawers_run_this_checkouts_pxart(tmp_path):
    out = tmp_path / "run"
    bench.main(["prepare", "--out", str(out), "--briefs", "walk", "--arms", "pxart", "--runs", "1", "--seed", "t"])
    sid = next(iter(json.loads((out / "sessions.json").read_text())))
    assert (out / "sessions" / sid / "work" / "tmp").is_dir()  # the prompt's tmp/, before any runner
    runner = tmp_path / "runner.py"
    runner.write_text("import shutil, subprocess, sys, pathlib\nsys.stdin.read()\n"
                      "pathlib.Path('which.txt').write_text(shutil.which('pxart'))\n"
                      "pathlib.Path('h.txt').write_text(subprocess.run(['pxart', '-h'], capture_output=True, "
                      "text=True).stdout)\n")
    import sys
    bench.main(["draw", str(out), "--runner", f"{sys.executable} {runner}"])
    work = out / "sessions" / sid / "work"
    assert pathlib.Path((work / "which.txt").read_text()) == (out / "bin" / "pxart").resolve()
    assert "pxart" in (work / "h.txt").read_text()
    assert str(ROOT / "pxart.py") in (out / "bin" / "pxart").read_text()


def test_only_pxart_drawers_get_the_shim_and_scratch_px_isnt_scored(tmp_path, monkeypatch):
    out = tmp_path / "run"
    bench.main(["prepare", "--out", str(out), "--briefs", "walk", "--arms", "pxart,python", "--runs", "1",
                "--seed", "t"])
    runner = tmp_path / "runner.py"
    runner.write_text("import os, sys, pathlib\nsys.stdin.read()\n"
                      "pathlib.Path('path.txt').write_text(os.environ.get('PATH', ''))\n")
    import sys
    monkeypatch.setenv("PATH", "")  # an empty PATH must not leave a trailing entry (the current folder)
    bench.main(["draw", str(out), "--runner", f"{sys.executable} {runner}"])
    shim = str((out / "bin").resolve())
    sessions = json.loads((out / "sessions.json").read_text())
    for sid, s in sessions.items():
        path = (out / "sessions" / sid / "work" / "path.txt").read_text()
        assert path == (shim if s["arm"] == "pxart" else "")
    sid = next(k for k, s in sessions.items() if s["arm"] == "pxart")
    work = out / "sessions" / sid / "work"
    (work / "tmp" / "scratch.px").write_text("pxart 1\nk #000000\nk\n")
    assert bench.px_files(work) == []
    (work / "walk.px").write_text("pxart 1\nk #000000\nk\n")
    assert bench.px_files(work) == [work / "walk.px"]
