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
--copies 2`, one pack per brief. `judge` gives each pack to two fresh reviewers (REVIEW.md on stdin, the pack folder
as the working directory), who write verdicts-1.json and verdicts-2.json. `report` joins them back (results.md).

DIR/sessions.json and the packs' manifests say which session is which arm: keep DIR away from the reviewers, and give
each one only its pack folder. Needs Pillow and pxart (this repo's pxart.py, or `pxart` on PATH).
"""
import argparse
import csv
import hashlib
import json
import os
import random
import shlex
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


def pxart_cmd():
    """pxart from this checkout, so the bench measures the pxart beside it."""
    return [sys.executable, str(REPO / "pxart.py")]


def load_briefs():
    return json.loads(BRIEFS.read_text())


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
              "Work only in this folder. When the PNGs are in out/, write NOTES.md here: two or three lines on how "
              "you drew it. Then stop."]
    return "\n".join(lines) + "\n"


def cmd_prepare(a):
    data = load_briefs()
    pilot = data.get("pilot", {})
    briefs = a.briefs.split(",") if a.briefs else pilot.get("briefs", list(data["briefs"]))
    arms = a.arms.split(",") if a.arms else pilot.get("arms", list(data["arms"]))
    runs = a.runs or pilot.get("runs", 5)
    for b in briefs:
        if b not in data["briefs"]:
            sys.exit(f"prepare: no brief {b!r}; briefs.json has {', '.join(data['briefs'])}")
    for m in arms:
        if m not in data["arms"]:
            sys.exit(f"prepare: no arm {m!r}; briefs.json has {', '.join(data['arms'])}")
    out = Path(a.out)
    if (out / "sessions.json").exists():
        sys.exit(f"prepare: {out} already has sessions.json; use a new --out")
    rng = random.Random(a.seed)
    sessions = {}
    for b in briefs:
        for m in arms:
            for r in range(1, runs + 1):
                sid = hashlib.sha256(f"{b}/{m}/{r}/{rng.random()}".encode()).hexdigest()[:10]
                work = out / "sessions" / sid / "work"
                (work / "out").mkdir(parents=True)
                (out / "sessions" / sid / "PROMPT.md").write_text(prompt_for(b, data["briefs"][b], data["arms"][m]))
                sessions[sid] = {"brief": b, "arm": m, "run": r}
    (out / "sessions.json").write_text(json.dumps(sessions, indent=2) + "\n")
    print(f"prepared {len(sessions)} session(s) in {out}/sessions: {len(briefs)} brief(s) x {len(arms)} arm(s) x "
          f"{runs} run(s); sessions.json says which is which (keep it from reviewers)")


# --- draw / judge: hand a prompt to a runner ------------------------------------------------------------------------

def run_one(runner, prompt_path, cwd, log_path):
    with open(prompt_path, "rb") as stdin, open(log_path, "wb") as log:
        return subprocess.run(shlex.split(runner), stdin=stdin, stdout=log, stderr=subprocess.STDOUT,
                              cwd=cwd).returncode


def cmd_draw(a):
    out = Path(a.dir)
    sessions = json.loads((out / "sessions.json").read_text())
    data = load_briefs()
    todo = []
    for sid, s in sessions.items():
        work = out / "sessions" / sid / "work"
        if all((work / "out" / o).exists() for o in data["briefs"][s["brief"]]["outputs"]):
            continue
        todo.append((sid, work))
    print(f"draw: {len(todo)} of {len(sessions)} session(s) to run")
    with ThreadPoolExecutor(a.jobs) as pool:
        codes = list(pool.map(lambda t: run_one(a.runner, out / "sessions" / t[0] / "PROMPT.md", t[1],
                                                out / "sessions" / t[0] / "runner.log"), todo))
    bad = [t[0] for t, c in zip(todo, codes) if c]
    if bad:
        print(f"draw: runner exited non-zero in {len(bad)} session(s): {', '.join(bad)} (runner.log in each)")


# --- score: faults, and the blind packs ----------------------------------------------------------------------------

def opaque_mask(im):
    return [a > 0 for a in im.getchannel("A").tobytes()]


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
         "holes": 0}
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
                for i in range(n):
                    a, b = masks[i - 1], masks[i]
                    diff = sum(a[y * fw + x] != b[y * fw + x] for y in range(y0, y1 + 1) for x in range(fw))
                    moved += diff >= 3
            f["shuffle"] = int(moved * 2 < n)  # the feet change in under half of the frame-to-frame steps
            if band and n % 2 == 0:  # the second stride's legs, colours and all, are the first's: one leg does all the
                y0, y1 = band        # walking (a limp), or the "other leg forward" frame repeats the first
                feet = [im.crop((0, y0, fw, y1 + 1)).tobytes() for im in frames]
                f["same_stride"] = sum(feet[i] == feet[i + n // 2] for i in range(n // 2))
    if brief["kind"] == "lit" and len(ims) == len(brief["outputs"]):
        light = {hexrgb(c) for c in brief["light"]}
        day, night = (ims.get(o) for o in brief["outputs"])
        count = lambda im: sum(p[3] > 0 and p[:3] in light for p in (im.getpixel((x, y)) for y in range(im.height) for x in range(im.width)))
        f["unlit"] = int(count(night) * 2 < max(1, count(day)))
    return f


def px_check(work):
    """For a pxart session: (files, files pxart check fails, files with a non-ASCII key)."""
    pxs = sorted(p for p in work.rglob("*.px") if "out" not in p.relative_to(work).parts[:1])
    failed = sum(subprocess.run(pxart_cmd() + ["check", str(p)], capture_output=True).returncode != 0 for p in pxs)
    nonascii = 0
    for p in pxs:
        try:
            p.read_text(encoding="ascii")
        except UnicodeDecodeError:
            nonascii += 1
    return len(pxs), failed, nonascii


def judge_image(brief, files):
    """The image a reviewer sees: the frames side by side, scaled up, on one flat grey."""
    ims = []
    for o in brief["outputs"]:
        try:
            ims.append(Image.open(files[o]).convert("RGBA"))
        except Exception:
            ims.append(Image.new("RGBA", tuple(brief["size"]), (0, 0, 0, 0)))
    scale = 6 if max(brief["size"]) <= 16 else 4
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

Each image shows the delivered frames side by side, scaled up {scale} times, on flat grey ({note}).

Look at every image. Score each from 1 to 5 on how well it does the brief, as pixel art a game could ship:
1 doesn't do it, 3 does it plainly, 5 does it well. Judge each on its own; the folder names mean nothing.

Write verdicts.json in this folder, every folder's id once:

    {{"<id>": {{"verdict": 4, "why": "one short line"}}, ...}}

Then stop.
"""


def cmd_score(a):
    out = Path(a.dir)
    sessions = json.loads((out / "sessions.json").read_text())
    data = load_briefs()
    rows = []
    for sid, s in sorted(sessions.items(), key=lambda kv: (kv[1]["brief"], kv[1]["arm"], kv[1]["run"])):
        brief = data["briefs"][s["brief"]]
        work = out / "sessions" / sid / "work"
        files = {o: work / "out" / o for o in brief["outputs"]}
        f = faults_for(brief, {o: p if p.exists() else None for o, p in files.items()})
        n, failed, nonascii = px_check(work) if s["arm"] == "pxart" else ("", "", "")
        rows.append({"session": sid, **s, **f, "px_files": n, "px_check_failed": failed, "non_ascii_px": nonascii})
        src = out / "judge-src" / s["brief"] / s["arm"]
        src.mkdir(parents=True, exist_ok=True)
        judge_image(brief, files).save(src / f"{sid}.png")
    with open(out / "faults.csv", "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    print(f"wrote {out}/faults.csv: {len(rows)} session(s)")
    for b in sorted({r["brief"] for r in rows}):
        pack = out / "review" / b
        if pack.exists():
            print(f"score: {pack} exists, left as it is")
            continue
        subprocess.run(pxart_cmd() + ["review-pack", str(out / "judge-src" / b), "-o", str(pack), "--copies", "2",
                                      "--manifest", str(out / "review" / f"{b}.manifest.json")], check=True,
                       stdout=subprocess.DEVNULL)
        brief = data["briefs"][b]
        scale = 6 if max(brief["size"]) <= 16 else 4
        note = "a tile is shown laid 3x3" if brief["kind"] == "tile" else "grey is the transparent background"
        (out / "review" / f"{b}.REVIEW.md").write_text(REVIEW.format(text=brief["text"], scale=scale, note=note))
        print(f"packed {pack}: give each of {REVIEWERS} fresh reviewers a copy of it, with {b}.REVIEW.md")


def cmd_judge(a):
    out = Path(a.dir)
    jobs = []
    for review in sorted((out / "review").glob("*.REVIEW.md")):
        b = review.name[:-len(".REVIEW.md")]
        for r in range(1, REVIEWERS + 1):
            target = out / "review" / f"{b}.verdicts-{r}.json"
            if target.exists():
                continue
            folder = out / "review" / f"{b}-reviewer-{r}"
            if not folder.exists():
                subprocess.run(["cp", "-r", str(out / "review" / b), str(folder)], check=True)
                (folder / "REVIEW.md").write_text(review.read_text())
            jobs.append((folder, target))

    def one(job):
        folder, target = job
        code = run_one(a.runner, folder / "REVIEW.md", folder, folder.parent / f"{folder.name}.log")
        if (folder / "verdicts.json").exists():
            target.write_text((folder / "verdicts.json").read_text())
        return code
    with ThreadPoolExecutor(a.jobs) as pool:
        list(pool.map(one, jobs))
    print(f"judge: {len(jobs)} review(s) run")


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
    sd = statistics.stdev(xs) if len(xs) > 1 else 0.0
    return f"{statistics.mean(xs):.2f} (runs {lo:.1f}-{hi:.1f}, sd {sd:.2f})"


def cmd_report(a):
    out = Path(a.dir)
    sessions = json.loads((out / "sessions.json").read_text())
    faults = list(csv.DictReader(open(out / "faults.csv")))
    lines = ["# Authoring bench results", "",
             f"{len(sessions)} drawing session(s). Scores are 1-5 from {REVIEWERS} fresh reviewers per brief, each "
             "seeing every render twice under different ids (review-pack --copies 2). A run's score is the mean of its "
             f"{REVIEWERS * 2} verdicts; an arm's is the mean of its runs, with the runs' range and sd.", ""]
    briefs = sorted({s["brief"] for s in sessions.values()})
    arms = list(dict.fromkeys(s["arm"] for s in sessions.values()))
    agree_lines = []
    lines += ["## Quality", "", "| brief | " + " | ".join(arms) + " |", "|---|" + "---|" * len(arms)]
    for b in briefs:
        manifest = json.loads((out / "review" / f"{b}.manifest.json").read_text())["items"]
        by_session = {}  # session id -> [scores]
        per_item = {}  # (session, copy) -> {reviewer: score}
        for r in range(1, REVIEWERS + 1):
            p = out / "review" / f"{b}.verdicts-{r}.json"
            if not p.exists():
                continue
            v = json.loads(p.read_text())
            if isinstance(v, list):
                v = {x["id"]: x for x in v}
            for iid, item in manifest.items():
                s = verdict_score(v.get(iid))
                if s is None:
                    continue
                sid = Path(item["source"]).stem
                by_session.setdefault(sid, []).append(s)
                per_item.setdefault((sid, item["copy"]), {})[r] = s
            copies = {}
            for (sid, c), sc in per_item.items():
                if r in sc:
                    copies.setdefault(sid, []).append(sc[r])
            pairs = [xs for xs in copies.values() if len(xs) == 2]
            if pairs:
                same = sum(x[0] == x[1] for x in pairs)
                agree_lines.append(f"- {b}, reviewer {r}: gave both copies of a render the same score for {same} of "
                                   f"{len(pairs)} renders ({100 * same // len(pairs)}%)")
        both = [sc for sc in per_item.values() if len(sc) == REVIEWERS]
        if both:
            near = sum(max(sc.values()) - min(sc.values()) <= 1 for sc in both)
            agree_lines.append(f"- {b}, reviewer 1 against reviewer 2: within 1 point on {near} of {len(both)} items "
                               f"({100 * near // len(both)}%)")
        cells = []
        for m in arms:
            runs = [statistics.mean(by_session[sid]) for sid, s in sessions.items()
                    if s["brief"] == b and s["arm"] == m and by_session.get(sid)]
            cells.append(spread(runs))
        lines.append(f"| {b} | " + " | ".join(cells) + " |")
    lines += ["", "## Reviewer agreement", ""] + agree_lines
    keys = ["missing", "size", "off_palette", "half_alpha", "identical", "shuffle", "same_stride", "unlit", "holes"]
    lines += ["", "## Checkable faults", "",
              "Runs with each fault, out of the arm's runs (a fault counted once per run however often it happens; "
              "`identical` and `same_stride` count frame pairs).", "",
              "| brief | arm | runs | " + " | ".join(keys) + " | runs with any |", "|---|---|---|" + "---|" * (len(keys) + 1)]
    for b in briefs:
        for m in arms:
            rs = [r for r in faults if r["brief"] == b and r["arm"] == m]
            cols = [str(sum(int(r[k]) > 0 for r in rs)) if k not in ("identical", "same_stride") else str(sum(int(r[k]) for r in rs))
                    for k in keys]
            anyf = sum(any(int(r[k]) > 0 for k in keys) for r in rs)
            lines.append(f"| {b} | {m} | {len(rs)} | " + " | ".join(cols) + f" | {anyf} |")
    pxr = [r for r in faults if r["arm"] == "pxart"]
    if pxr:
        lines += ["", f"pxart runs: {sum(int(r['px_files'] or 0) for r in pxr)} .px file(s), "
                  f"{sum(int(r['px_check_failed'] or 0) for r in pxr)} failing `pxart check`, "
                  f"{sum(int(r['non_ascii_px'] or 0) for r in pxr)} with a non-ASCII byte."]
    (out / "results.md").write_text("\n".join(lines) + "\n")
    print(f"wrote {out}/results.md")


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
        q.add_argument("--runs", type=int, help="runs per brief per arm (default: briefs.json's pilot)")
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
