#!/usr/bin/env python3
"""The authoring bench: does pxart change what a model draws, or only the faults it leaves?

    python3 bench/author/run.py all --out DIR --runner 'CMD'     prepare, draw, score, judge, report
    python3 bench/author/run.py prepare --out DIR [--briefs walk,lamp] [--arms pxart,python] [--runs 5]
    python3 bench/author/run.py draw DIR --runner 'CMD' [--jobs 4]
    python3 bench/author/run.py score DIR
    python3 bench/author/run.py judge DIR --runner 'CMD' [--jobs 4]
    python3 bench/author/run.py report DIR

A session is one fresh drawer: DIR/sessions/<id>/PROMPT.md and its folder work/, where the PNGs go in work/out/.
`draw` runs CMD once per session with PROMPT.md on stdin and work/ as the working directory, so CMD is any agent
that reads a prompt and works in a folder (a fresh session each time). Without --runner you can hand the prompts to
drawers yourself; `score` reads whatever is in work/out/.

`score` counts each session's checkable faults (faults.csv) and packs the renders blind with `pxart review-pack
--copies 2`, one pack per brief. It copies each pack once per reviewer into DIR.reviewers/<brief>-<n>/, beside DIR
rather than in it, with REVIEW.md: the instructions. `judge` runs the runner in each of those folders (REVIEW.md on
stdin); each reviewer writes verdicts.json there. Without --runner, give each folder to a fresh reviewer yourself.
`report` reads every verdicts.json back and joins them to the sessions (results.md).

DIR/sessions.json and DIR/review/*.manifest.json say which session is which arm: a reviewer gets only its own
DIR.reviewers/ folder. Needs Pillow and pxart (this repo's pxart.py).
"""
import argparse
import csv
import hashlib
import json
import os
import random
import re
import shlex
import shutil
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
BRIEFS = HERE / "briefs.json"
REVIEWERS = 2
BG = (184, 184, 184, 255)
SAME_STRIDE_PX = 3  # feet that differ in this many pixels or fewer look the same at sprite size


def pxart_cmd():
    """pxart from this checkout, so the bench measures the pxart beside it."""
    return [sys.executable, str(REPO / "pxart.py")]


def load_briefs():
    return json.loads(BRIEFS.read_text())


def die(msg):
    sys.exit(f"run.py: {msg}")


def load_sessions(out):
    p = Path(out) / "sessions.json"
    if not p.exists():
        die(f"{out}: no sessions.json; give the folder `prepare --out` made")
    return json.loads(p.read_text())


def reviewers_dir(out):
    out = Path(out).resolve()
    return out.parent / f"{out.name}.reviewers"


def split(arg):
    return [x.strip() for x in arg.split(",") if x.strip()]


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# --- prepare -------------------------------------------------------------------------------------------------------

def palette_table(pal):
    return "\n".join(f"    {k}  {v}" for k, v in pal.items())


def prompt_for(name, brief, arm_text):
    w, h = brief["size"]
    pals = brief["palettes"]
    lines = [f"# Brief: {name}", "", brief["text"], "",
             f"Size: {w}x{h} pixels per image.", ""]
    if len(pals) == 1:
        lines += ["Palette (use only these colours; the letters are suggested keys):",
                  palette_table(next(iter(pals.values()))), ""]
    else:
        for pname, pal in pals.items():
            lines += [f"Palette '{pname}' (use only these colours; the letters are suggested keys):",
                      palette_table(pal), ""]
    lines += ["Deliver these PNGs, at exactly that size (1 image pixel = 1 sprite pixel, no scaling), in the folder "
              "out/ under this one:", ""]
    lines += [f"    out/{o}" for o in brief["outputs"]]
    lines += ["", arm_text, "",
              "Work only in this folder. Write previews and scratch files here too (tmp/ is yours), never in /tmp: "
              "other drawers run at the same time. When the PNGs are in out/, write NOTES.md here: two or three lines "
              "on how you drew it. Then stop."]
    return "\n".join(lines) + "\n"


def cmd_prepare(a):
    data = load_briefs()
    pilot = data.get("pilot", {})
    briefs = split(a.briefs) if a.briefs else pilot.get("briefs", list(data["briefs"]))
    arms = split(a.arms) if a.arms else pilot.get("arms", list(data["arms"]))
    runs = pilot.get("runs", 5) if a.runs is None else a.runs
    if runs < 1:
        die(f"prepare: --runs {runs}: at least 1")
    for b in briefs:
        if b not in data["briefs"]:
            die(f"prepare: no brief {b!r}; briefs.json has {', '.join(data['briefs'])}")
    for m in arms:
        if m not in data["arms"]:
            die(f"prepare: no arm {m!r}; briefs.json has {', '.join(data['arms'])}")
    out = Path(a.out)
    if out.exists() and any(out.iterdir()):
        die(f"prepare: {out} isn't empty; use a new --out")
    if reviewers_dir(out).exists():
        die(f"prepare: {reviewers_dir(out)} exists from an earlier run; use a new --out or remove it")
    rng = random.Random(a.seed)
    sessions = {}
    for b in briefs:
        for m in arms:
            for r in range(1, runs + 1):
                sid = hashlib.sha256(f"{b}/{m}/{r}/{rng.random()}".encode()).hexdigest()[:10]
                work = out / "sessions" / sid / "work"
                (work / "out").mkdir(parents=True)
                (work / "tmp").mkdir()  # the prompt's "tmp/ is yours", for a drawer handed the folder by hand too
                (out / "sessions" / sid / "PROMPT.md").write_text(prompt_for(b, data["briefs"][b], data["arms"][m]))
                sessions[sid] = {"brief": b, "arm": m, "run": r}
    (out / "sessions.json").write_text(json.dumps(sessions, indent=2) + "\n")
    pxart_shim(out)  # DIR/bin/pxart, for drawers handed their folders by hand too
    print(f"prepared {len(sessions)} session(s) in {out}/sessions: {len(briefs)} brief(s) x {len(arms)} arm(s) x "
          f"{runs} run(s); sessions.json says which is which (keep it from reviewers)")


# --- draw / judge: hand a prompt to a runner ------------------------------------------------------------------------

def pxart_shim(out):
    """DIR/bin/pxart: a `pxart` command that runs this checkout's pxart.py, so a drawer runs the pxart that `score`
    measures, whether or not one is installed. Returns DIR/bin."""
    bin_ = out / "bin"
    bin_.mkdir(exist_ok=True)
    shim = bin_ / "pxart"
    shim.write_text(f"#!/bin/sh\nexec {shlex.join(pxart_cmd())} \"$@\"\n")
    shim.chmod(0o755)
    return bin_


def run_one(runner, prompt_path, cwd, log_path, tmp, bin_=None):
    """Run the runner once, with its own temp folder (TMPDIR, TMP and TEMP all point at `tmp`), so temp files made
    by sessions that run at once don't meet, and with `bin_` (pxart_shim; a pxart drawer's) first on PATH."""
    tmp.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "TMPDIR": str(tmp.resolve()), "TMP": str(tmp.resolve()), "TEMP": str(tmp.resolve())}
    if bin_ is not None:  # no empty entry: on PATH that is the current folder
        env["PATH"] = os.pathsep.join([str(bin_.resolve())] + [x for x in [os.environ.get("PATH")] if x])
    with open(prompt_path, "rb") as stdin, open(log_path, "wb") as log:
        return subprocess.run(shlex.split(runner), stdin=stdin, stdout=log, stderr=subprocess.STDOUT,
                              cwd=cwd, env=env).returncode


def cmd_draw(a):
    out = Path(a.dir)
    sessions = load_sessions(out)
    data = load_briefs()
    todo = []
    for sid, s in sessions.items():
        work = out / "sessions" / sid / "work"
        if all((work / "out" / o).exists() for o in data["briefs"][s["brief"]]["outputs"]):
            continue
        todo.append((sid, work))
    print(f"draw: {len(todo)} of {len(sessions)} session(s) to run")
    bin_ = pxart_shim(out)
    with ThreadPoolExecutor(a.jobs) as pool:
        codes = list(pool.map(lambda t: run_one(a.runner, out / "sessions" / t[0] / "PROMPT.md", t[1],
                                                out / "sessions" / t[0] / "runner.log", t[1] / "tmp",
                                                bin_ if sessions[t[0]]["arm"] == "pxart" else None), todo))
    bad = [t[0] for t, c in zip(todo, codes) if c]
    if bad:
        print(f"draw: runner exited non-zero in {len(bad)} session(s): {', '.join(bad)} (runner.log in each)")


# --- score: faults, and the blind packs ----------------------------------------------------------------------------

def opaque_mask(im):
    return [a > 0 for a in im.getchannel("A").tobytes()]


def band_diff(a, b, w, h, y0, y1, dx, dy):
    """Pixels of rows y0..y1 where mask a and mask b shifted by dx,dy differ (off the canvas counts as clear)."""
    def at(m, x, y):
        return 0 <= x < w and 0 <= y < h and m[y * w + x]
    return sum(at(a, x, y) != at(b, x - dx, y - dy) for y in range(y0, y1 + 1) for x in range(w))


def feet_band(masks, w, h):
    """The rows of the lowest 6 opaque rows across all frames: where the feet are."""
    low = -1
    for m in masks:
        for i, on in enumerate(m):
            if on:
                low = max(low, i // w)
    if low < 0:
        return None
    return max(0, low - 5), low


def faults_for(brief, files):
    """{fault: count} for one session's PNGs (None for a missing file)."""
    w, h = brief["size"]
    f = {"missing": 0, "size": 0, "off_palette": 0, "half_alpha": 0, "identical": 0, "shuffle": 0, "same_stride": 0, "unlit": 0,
         "holes": 0, "off_arm": 0}
    ims = {}
    for name, path in files.items():
        try:
            ims[name] = Image.open(path).convert("RGBA")
        except Exception:
            f["missing"] += 1
    for name, im in ims.items():
        if im.size != (w, h):
            f["size"] += 1
        pal_name = brief.get("palette_of", {}).get(name, next(iter(brief["palettes"])))
        allowed = {hexrgb(c) for c in brief["palettes"][pal_name].values()}
        px = [tuple(im.getpixel((x, y))) for y in range(im.height) for x in range(im.width)]
        if any(p[3] > 0 and p[:3] not in allowed for p in px):
            f["off_palette"] += 1
        if any(0 < p[3] < 255 for p in px):
            f["half_alpha"] += 1
        if brief["kind"] == "tile" and any(p[3] < 255 for p in px):
            f["holes"] += 1
    frames = [ims.get(o) for o in brief["outputs"]]
    animated = brief["kind"] in ("walk", "walk-free") and len(frames) > 1 and all(frames)
    if animated and len({im.size for im in frames}) == 1:
        n = len(frames)
        pairs = [(frames[i - 1], frames[i]) for i in range(n)]  # cyclic: the loop's last frame into its first
        f["identical"] = sum(a.tobytes() == b.tobytes() for a, b in pairs)
        if brief["kind"] == "walk":
            fw, fh = frames[0].size
            masks = [opaque_mask(im) for im in frames]
            band = feet_band(masks, fw, fh)
            moved = 0
            if band:
                y0, y1 = band
                for i in range(n):  # the feet moved if no small shift (a slide, a bob) lines the two bands up
                    a, b = masks[i - 1], masks[i]
                    moved += min(band_diff(a, b, fw, fh, y0, y1, dx, dy)
                                 for dx in range(-3, 4) for dy in range(-2, 3)) >= 3
            f["shuffle"] = int(moved * 2 < n)  # the feet change in under half of the frame-to-frame steps
            if band and n % 2 == 0:  # the second stride's feet look like the first's, colours and all (3 px or fewer
                y0, y1 = band        # differ): a viewer can't tell which leg leads, whether one leg leads both times
                feet = [list(im.crop((0, y0, fw, y1 + 1)).tobytes()) for im in frames]  # or both legs are one colour
                px = lambda b: [tuple(b[j:j + 4]) for j in range(0, len(b), 4)]
                f["same_stride"] = sum(sum(p != q for p, q in zip(px(feet[i]), px(feet[i + n // 2]))) <= SAME_STRIDE_PX
                                       for i in range(n // 2))
    if brief["kind"] == "lit" and len(ims) == len(brief["outputs"]):
        light = {hexrgb(c) for c in brief["light"]}
        day, night = (ims.get(o) for o in brief["outputs"])
        count = lambda im: sum(p[3] > 0 and p[:3] in light for p in (im.getpixel((x, y)) for y in range(im.height) for x in range(im.width)))
        f["unlit"] = int(count(night) * 2 < max(1, count(day)))
    return f


def px_files(work):
    return sorted(p for p in work.rglob("*.px") if p.relative_to(work).parts[0] not in ("out", "tmp"))  # tmp/: scratch


def px_check(work):
    """For a pxart session: (files, files pxart check fails, files with a non-ASCII palette key)."""
    pxs = px_files(work)
    failed = sum(subprocess.run(pxart_cmd() + ["check", str(p)], capture_output=True).returncode != 0 for p in pxs)
    keyline = re.compile(r"^(\S)\s+(#|transparent\b)")  # a palette line: one key, then its colour
    nonascii = sum(any((m := keyline.match(line)) and not m.group(1).isascii()
                       for line in p.read_text(encoding="utf-8", errors="replace").splitlines()) for p in pxs)
    return len(pxs), failed, nonascii


def judge_scale(brief):
    """Scaled so the frames are at least 192px tall: a 1-pixel detail is then a 6px block or more."""
    return max(6, -(-192 // brief["size"][1]))


def judge_image(brief, files):
    """The image a reviewer sees: the frames side by side, scaled up, on one flat grey."""
    ims = []
    for o in brief["outputs"]:
        try:
            ims.append(Image.open(files[o]).convert("RGBA"))
        except Exception:
            ims.append(Image.new("RGBA", tuple(brief["size"]), (0, 0, 0, 0)))
    scale = judge_scale(brief)
    gap = 2
    w = sum(im.width for im in ims) + gap * (len(ims) + 1)
    h = max(im.height for im in ims) + gap * 2
    sheet = Image.new("RGBA", (w, h), BG)
    x = gap
    for im in ims:
        sheet.alpha_composite(im, (x, gap))
        x += im.width + gap
    if brief["kind"] == "tile":  # a tile is judged laid 3x3, as it is used
        t = ims[0]
        sheet = Image.new("RGBA", (t.width * 3, t.height * 3), BG)
        for y in range(3):
            for x in range(3):
                sheet.alpha_composite(t, (x * t.width, y * t.height))
    return sheet.resize((sheet.width * scale, sheet.height * scale), Image.NEAREST)


REVIEW = """# Review

Each folder here holds one image.png: someone's answer to this brief.

> {text}

Each image shows what was delivered (several frames side by side), scaled up {scale} times, on flat grey ({note}).

Look at every image. Score each from 1 to 5 on how well it does the brief, as pixel art a game could ship:
1 doesn't do it, 3 does it plainly, 5 does it well. Judge each on its own; the folder names mean nothing.

Write verdicts.json in this folder, every folder's id once:

    {{"<id>": {{"verdict": 4, "why": "one short line"}}, ...}}

Work only in this folder, and keep any scratch files out of /tmp: other reviewers run at the same time. Then stop.
"""


def cmd_score(a):
    out = Path(a.dir)
    sessions = load_sessions(out)
    data = load_briefs()
    rows = []
    for sid, s in sorted(sessions.items(), key=lambda kv: (kv[1]["brief"], kv[1]["arm"], kv[1]["run"])):
        brief = data["briefs"][s["brief"]]
        work = out / "sessions" / sid / "work"
        files = {o: work / "out" / o for o in brief["outputs"]}
        f = faults_for(brief, {o: p if p.exists() else None for o, p in files.items()})
        gone = [o for o, p in files.items() if not p.exists()]
        if gone:
            print(f"score: session {sid} ({s['brief']}, {s['arm']}, run {s['run']}) is missing {', '.join(gone)}: "
                  "a blank image stands in for each in the pack")
        n, failed, nonascii = px_check(work) if s["arm"] == "pxart" else ("", "", "")
        # a pxart run with no .px, or a plain run with .px files, didn't stay in its arm
        f["off_arm"] = int((s["arm"] == "pxart") != bool(px_files(work)))
        rows.append({"session": sid, **s, **f, "px_files": n, "px_check_failed": failed, "non_ascii_px": nonascii})
        src = out / "judge-src" / s["brief"] / s["arm"]
        src.mkdir(parents=True, exist_ok=True)
        judge_image(brief, files).save(src / f"{sid}.png")
    with open(out / "faults.csv", "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    keys = [k for k in rows[0] if k not in ("session", "brief", "arm", "run", "px_files", "px_check_failed",
                                             "non_ascii_px")]
    faulty = [r for r in rows if any(int(r[k]) for k in keys)]
    print(f"wrote {out}/faults.csv: {len(rows)} session(s), {len(faulty)} with a fault")
    for r in faulty:
        print(f"  {r['session']} ({r['brief']}, {r['arm']}, run {r['run']}): "
              + ", ".join(f"{k} {r[k]}" for k in keys if int(r[k])))
    for b in sorted({r["brief"] for r in rows}):
        pack = out / "review" / b
        digest = hashlib.sha256(b"".join(p.read_bytes() for p in sorted((out / "judge-src" / b).rglob("*.png"))))
        stamp = out / "review" / f"{b}.judge-src.sha256"
        if pack.exists():
            if stamp.exists() and stamp.read_text().strip() == digest.hexdigest():
                print(f"score: {b}: the pack is up to date, left as it is")
                continue
            die(f"score: {b}: the renders changed since {pack} was packed, so its reviews would be of the old ones; "
                f"remove {pack}, {out}/review/{b}.* and {reviewers_dir(out)}/{b}-* to pack again")
        subprocess.run(pxart_cmd() + ["review-pack", str(out / "judge-src" / b), "-o", str(pack), "--copies", "2",
                                      "--manifest", str(out / "review" / f"{b}.manifest.json")], check=True,
                       stdout=subprocess.DEVNULL)
        stamp.write_text(digest.hexdigest() + "\n")
        brief = data["briefs"][b]
        note = "a tile is shown laid 3x3" if brief["kind"] == "tile" else "grey is the transparent background"
        review = REVIEW.format(text=brief["text"], scale=judge_scale(brief), note=note)
        manifest = json.loads((out / "review" / f"{b}.manifest.json").read_text())["items"]
        for r in range(1, REVIEWERS + 1):  # reviewer r gets copy r of each render: each judges every render once,
            folder = reviewers_dir(out) / f"{b}-{r}"  # and the two copies' verdicts come from separate reviewers
            folder.mkdir(parents=True)
            for iid, item in manifest.items():
                if item["copy"] == r:
                    shutil.copytree(pack / iid, folder / iid)
            (folder / "REVIEW.md").write_text(review)
        print(f"packed {b}: {REVIEWERS} reviewer folders, {reviewers_dir(out)}/{b}-1 to -{REVIEWERS}. Give each to a "
              "fresh reviewer (or run `judge DIR --runner CMD`); it reads REVIEW.md and writes verdicts.json there")


def cmd_judge(a):
    out = Path(a.dir)
    load_sessions(out)
    folders = sorted(f for f in reviewers_dir(out).glob("*-*") if (f / "REVIEW.md").exists()
                     and not (f / "verdicts.json").exists())
    if not folders and not reviewers_dir(out).exists():
        die(f"judge: no {reviewers_dir(out)}; run `score` first")

    def one(folder):
        return run_one(a.runner, folder / "REVIEW.md", folder, folder.parent / f"{folder.name}.log",
                       folder.parent / f"{folder.name}.tmp")
    with ThreadPoolExecutor(a.jobs) as pool:
        codes = list(pool.map(one, folders))
    missing = [f.name for f in folders if not (f / "verdicts.json").exists()]
    print(f"judge: {len(folders)} review(s) run" + (f"; no verdicts.json from {', '.join(missing)}" if missing else ""))


# --- report --------------------------------------------------------------------------------------------------------

def verdict_score(v):
    if isinstance(v, dict):
        v = v.get("verdict")
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def spread(xs):
    if not xs:
        return "-"
    lo, hi = min(xs), max(xs)
    if len(xs) == 1:
        return f"{xs[0]:.2f} (1 run)"
    return f"{statistics.mean(xs):.2f} (runs {lo:.2f}-{hi:.2f}, sd {statistics.stdev(xs):.2f})"


APPLIES = {"*": {"missing", "size", "off_palette", "half_alpha", "off_arm"},
           "walk": {"identical", "shuffle", "same_stride"}, "walk-free": {"identical"}, "lit": {"unlit"},
           "tile": {"holes"}}


def cmd_report(a):
    out = Path(a.dir)
    data = load_briefs()
    if not (out / "faults.csv").exists():
        die(f"report: no {out}/faults.csv; run `score` first")
    sessions = load_sessions(out)
    faults = list(csv.DictReader(open(out / "faults.csv")))
    lines = ["# Authoring bench results", "",
             f"{len(sessions)} drawing session(s). Scores are 1-5 from {REVIEWERS} fresh reviewers per brief; the pack holds "
             "each render twice under different ids (review-pack --copies 2), one copy per reviewer. A run's score is "
             "the mean of its "
             "verdicts; an arm's is the mean of its runs, with the runs' range and sd.", ""]
    briefs = sorted({s["brief"] for s in sessions.values()})
    arms = list(dict.fromkeys(s["arm"] for s in sessions.values()))
    agree_lines = []
    problems = []
    lines += ["## Quality", "", "| brief | " + " | ".join(arms) + " |", "|---|" + "---|" * len(arms)]
    for b in briefs:
        mpath = out / "review" / f"{b}.manifest.json"
        if not mpath.exists():
            die(f"report: no {mpath}; run `score` first")
        manifest = json.loads(mpath.read_text())["items"]
        by_session = {}  # session id -> [scores]
        per_item = {}  # (session, copy) -> {reviewer: score}
        for r in range(1, REVIEWERS + 1):
            p = reviewers_dir(out) / f"{b}-{r}" / "verdicts.json"
            if not p.exists():
                problems.append(f"{b}, reviewer {r}: no verdicts ({p})")
                continue
            try:
                v = json.loads(p.read_text())
            except json.JSONDecodeError as e:
                problems.append(f"{b}, reviewer {r}: {p} isn't JSON ({e})")
                continue
            if isinstance(v, list):
                v = {str(x.get("id")): x for x in v if isinstance(x, dict)}
            extra = sorted(set(v) - set(manifest))  # ids of the other reviewer's copy are fine for a pack judged whole
            if extra:
                problems.append(f"{b}, reviewer {r}: {len(extra)} id(s) not in the pack, left out: {', '.join(extra[:5])}")
            own = {i for i in manifest if (p.parent / i).is_dir()} or set(manifest)  # the ids in this reviewer's folder
            for iid, item in manifest.items():
                if iid not in own:
                    continue
                s = verdict_score(v.get(iid))
                if s is None or not 1 <= s <= 5:
                    problems.append(f"{b}, reviewer {r}: id {iid}: "
                                    + ("no score" if iid not in v else f"{v.get(iid)!r} isn't a score from 1 to 5")
                                    + ", left out")
                    continue
                sid = Path(item["source"]).stem
                by_session.setdefault(sid, []).append(s)
                per_item.setdefault(sid, {}).setdefault(r, []).append(s)
            pairs = [sc[r] for sc in per_item.values() if len(sc.get(r, [])) == 2]  # a reviewer given both copies
            if pairs:
                same = sum(x[0] == x[1] for x in pairs)
                agree_lines.append(f"- {b}, reviewer {r}: gave both copies of a render the same score for {same} of "
                                   f"{len(pairs)} renders ({100 * same // len(pairs)}%)")
        both = [[statistics.mean(xs) for xs in sc.values()] for sc in per_item.values() if len(sc) == REVIEWERS]
        if both:
            near = sum(max(sc) - min(sc) <= 1 for sc in both)
            same = sum(max(sc) == min(sc) for sc in both)
            agree_lines.append(f"- {b}, reviewer 1 against reviewer 2: the same score on {same} of {len(both)} renders "
                               f"({100 * same // len(both)}%), within 1 point on {near} ({100 * near // len(both)}%)")
        cells = []
        for m in arms:
            runs = [statistics.mean(by_session[sid]) for sid, s in sessions.items()
                    if s["brief"] == b and s["arm"] == m and by_session.get(sid)]
            cells.append(spread(runs))
        lines.append(f"| {b} | " + " | ".join(cells) + " |")
    lines += ["", "## Reviewer agreement", ""] + (agree_lines or ["- no reviewer gave verdicts"])
    if problems:
        lines += ["", "## Verdicts left out", ""] + [f"- {x}" for x in problems]
    keys = ["missing", "size", "off_palette", "half_alpha", "identical", "shuffle", "same_stride", "unlit", "holes",
            "off_arm"]
    lines += ["", "## Checkable faults", "",
              "Runs with each fault, out of the arm's runs (a fault counted once per run however often it happens; "
              "`identical` and `same_stride` count frame pairs).", "",
              "| brief | arm | runs | " + " | ".join(k + " (pairs)" * (k in ("identical", "same_stride")) for k in keys)
              + " | runs with any |", "|---|---|---|" + "---|" * (len(keys) + 1)]
    for b in briefs:
        for m in arms:
            rs = [r for r in faults if r["brief"] == b and r["arm"] == m]
            kind = data["briefs"][b]["kind"]
            cols = ["n/a" if k not in APPLIES.get(kind, APPLIES["*"]) and k not in APPLIES["*"]
                    else str(sum(int(r[k]) > 0 for r in rs)) if k not in ("identical", "same_stride")
                    else str(sum(int(r[k]) for r in rs)) for k in keys]
            anyf = sum(any(int(r[k]) > 0 for k in keys) for r in rs)
            lines.append(f"| {b} | {m} | {len(rs)} | " + " | ".join(cols) + f" | {anyf} |")
    lines += ["", "n/a: a fault this brief can't have (a shuffle in a still, holes outside a tile)."]
    pxr = [r for r in faults if r["arm"] == "pxart"]
    if pxr:
        lines += ["", f"pxart runs: {sum(int(r['px_files'] or 0) for r in pxr)} .px file(s), "
                  f"{sum(int(r['px_check_failed'] or 0) for r in pxr)} failing `pxart check`, "
                  f"{sum(int(r['non_ascii_px'] or 0) for r in pxr)} with a non-ASCII byte."]
    (out / "results.md").write_text("\n".join(lines) + "\n")
    print(f"wrote {out}/results.md")
    for x in problems:
        print(f"report: {x}")


def cmd_all(a):
    cmd_prepare(a)
    a.dir = a.out
    cmd_draw(a)
    cmd_score(a)
    cmd_judge(a)
    cmd_report(a)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("prepare", "all"):
        q = sub.add_parser(name)
        q.add_argument("--out", required=True)
        q.add_argument("--briefs", help="comma-separated (default: briefs.json's pilot)")
        q.add_argument("--arms", help="comma-separated (default: briefs.json's pilot)")
        q.add_argument("--runs", type=int, help="runs per brief per arm, 1 or more (default: briefs.json's pilot)")
        q.add_argument("--seed", default=None)
        if name == "all":
            q.add_argument("--runner", required=True)
            q.add_argument("--jobs", type=int, default=4)
    for name in ("draw", "judge"):
        q = sub.add_parser(name)
        q.add_argument("dir")
        q.add_argument("--runner", required=True, help="the agent command; it reads the prompt on stdin")
        q.add_argument("--jobs", type=int, default=4)
    for name in ("score", "report"):
        sub.add_parser(name).add_argument("dir")
    a = p.parse_args(argv)
    {"prepare": cmd_prepare, "draw": cmd_draw, "score": cmd_score, "judge": cmd_judge, "report": cmd_report,
     "all": cmd_all}[a.cmd](a)


if __name__ == "__main__":
    main()
