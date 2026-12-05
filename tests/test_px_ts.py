"""js/px.ts draws what pxart.py renders, byte for byte: every slot color picked alone too.

Every frame of every .px under examples/ (and tests/fixtures/px_ts/, for alpha colors, slot lists
and variants that come through @palette), in the base palette and in each variant, is drawn by px.ts
under node (js/px-dump.ts) and by pxart.py's Doc.image: the same frames in the same order, and
identical RGBA bytes. px.ts doesn't validate, so a file pxart.py refuses (examples/09-check/broken.px)
is left out. Needs node 22.18 or newer, which runs TypeScript as is; without it the test skips,
except under CI (CI set), where it fails.
"""
import json
import os
import pathlib
import shutil
import subprocess
import tempfile

import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pxart  # noqa: E402

NODE = shutil.which("node")
REFUSED = {"broken.px"}  # check's worked example: pxart.py reports its errors and draws nothing


def example_files():
    found = [*(ROOT / "examples").rglob("*.px"), *(ROOT / "tests" / "fixtures" / "px_ts").glob("*.px")]
    return sorted(p for p in found if p.name not in REFUSED)


def pxart_renders(path):
    """[((frame id, variant or '', slot pick or ''), (w, h, RGBA bytes))], in order, as pxart.py renders them:
    each variant in the base palette, then with each slot color picked alone (k=i, i >= 1, keys in order)."""
    doc = pxart.parse(path, palette_only=not pxart._has_grid(path))
    slots = doc.slots()
    picks = [("", None)] + [(f"{k}={i}", {k: i}) for k in sorted(slots) for i in range(1, len(slots[k]))]
    out = []
    for variant in ["", *pxart.variant_names(doc)]:
        for pick, chosen in picks:
            for f in doc.frames:
                im = doc.image(f, variant or None, chosen)
                out.append(((f.id or "", variant, pick), (im.width, im.height, im.tobytes())))
    return out


def skip(reason):
    if os.environ.get("CI"):
        pytest.fail(f"{reason}: CI must run this test")
    pytest.skip(reason)


def test_px_ts_draws_every_example_as_pxart_does():
    if not NODE:
        skip("node isn't installed")
def test_px_ts_draws_every_example_as_pxart_does():
    files = example_files()
    with tempfile.TemporaryDirectory() as tmp:
        proc = subprocess.run(
            [NODE, str(ROOT / "js" / "px-dump.ts"), tmp, *map(str, files)], capture_output=True, text=True
        )
        if proc.returncode != 0 and "Unknown file extension" in proc.stderr:
            skip("this node can't run TypeScript directly (needs 22.18 or newer)")
        assert proc.returncode == 0, proc.stderr
        index = json.loads((pathlib.Path(tmp) / "index.json").read_text())
        blob = (pathlib.Path(tmp) / "rgba.bin").read_bytes()

    errors = [f"{e['file']}: {e['error']}" for e in index if "error" in e]
    assert not errors, "px.ts couldn't read:\n" + "\n".join(errors)
    ours = {}
    for e in index:
        ours.setdefault(e["file"], []).append(
            ((e["frame"], e["variant"], e["pick"]), (e["w"], e["h"], blob[e["offset"] : e["offset"] + e["w"] * e["h"] * 4]))
        )

    checked, problems = 0, []
    for path in files:
        want_list = pxart_renders(path)
        got_list = ours.get(str(path), [])
        rel = path.relative_to(ROOT).as_posix()
        if [k for k, _ in got_list] != [k for k, _ in want_list]:
            problems.append(f"{rel}: px.ts lists frames x variants {[k for k, _ in got_list][:6]}..., "
                            f"pxart.py {[k for k, _ in want_list][:6]}... (order or count differs)")
        want, got = dict(want_list), dict(got_list)
        for key in sorted(set(want) | set(got)):
            name = f"{rel}:{key[0]}{'%' + key[1] if key[1] else ''}{' ' + key[2] if key[2] else ''}"
            if key not in got:
                problems.append(f"{name}: px.ts has no such frame")
            elif key not in want:
                problems.append(f"{name}: pxart.py has no such frame")
            elif got[key] != want[key]:
                (w, h, a), (W, H, b) = got[key], want[key]
                n = sum(a[i : i + 4] != b[i : i + 4] for i in range(0, len(b), 4)) if (w, h) == (W, H) else None
                problems.append(f"{name}: " + (f"{w}x{h} vs pxart's {W}x{H}" if n is None else f"{n} px differ"))
            checked += 1
    assert checked > 250, f"only {checked} frames x variants checked"
    assert not problems, f"{len(problems)} of {checked} differ:\n" + "\n".join(problems[:40])


def test_px_ts_runtime_helpers():
    """slotsOf, slot picks and mixPalettes: js/px.test.ts under node --test."""
    if not NODE:
        skip("node isn't installed")
    proc = subprocess.run([NODE, "--test", "js/px.test.ts"], cwd=ROOT, capture_output=True, text=True)
    if proc.returncode != 0 and "Unknown file extension" in proc.stderr:
        skip("this node can't run TypeScript directly (needs 22.18 or newer)")
    assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-2000:]


def test_px_ts_reads_ramps_as_pxart_does():
    """doc.ramps (PX-32): each file's @ramp lines, its imports' first and its own winning a name, as Doc.all_ramps."""
    if not NODE:
        skip("node isn't installed")
    files = example_files()
    with tempfile.TemporaryDirectory() as tmp:
        proc = subprocess.run(
            [NODE, str(ROOT / "js" / "px-dump.ts"), tmp, *map(str, files)], capture_output=True, text=True
        )
        if proc.returncode != 0 and "Unknown file extension" in proc.stderr:
            skip("this node can't run TypeScript directly (needs 22.18 or newer)")
        assert proc.returncode == 0, proc.stderr
        theirs = json.loads((pathlib.Path(tmp) / "ramps.json").read_text())
    seen = 0
    for path in files:
        doc = pxart.parse(path, palette_only=not pxart._has_grid(path))
        want = doc.all_ramps()
        assert theirs[str(path)] == want, path
        seen += bool(want)
    assert seen >= 2  # the fixtures' ramps-pal.px and ramps.px at least


def test_px_ts_ends_a_variants_key_lines_at_a_ramp_line(tmp_path):
    """A key line after '@ramp' that follows a @variant's lines is a base key, in px.ts as in pxart.py (PX-32)."""
    if not NODE:
        skip("node isn't installed")
    p = tmp_path / "v.px"
    p.write_text("pxart 1\na #102030\n@variant night\na #000010\n@ramp r a\nb #ffffff\n\nab\n")
    out = tmp_path / "out"
    out.mkdir()
    proc = subprocess.run([NODE, str(ROOT / "js" / "px-dump.ts"), str(out), str(p)], capture_output=True, text=True)
    if proc.returncode != 0 and "Unknown file extension" in proc.stderr:
        skip("this node can't run TypeScript directly (needs 22.18 or newer)")
    assert proc.returncode == 0, proc.stderr
    index = json.loads((out / "index.json").read_text())
    blob = (out / "rgba.bin").read_bytes()
    ours = [((e["frame"], e["variant"], e["pick"]), (e["w"], e["h"], blob[e["offset"]: e["offset"] + e["w"] * e["h"] * 4]))
            for e in index]
    assert ours == pxart_renders(p)
    assert json.loads((out / "ramps.json").read_text()) == {str(p): {"r": ["a"]}}
