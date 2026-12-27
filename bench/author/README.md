# The authoring bench: does pxart change what a model draws?

This bench gives the same drawing brief to fresh model sessions in different arms:
- **pxart:** draw with pxart;
- **python:** draw with plain Python and Pillow;
- **instructed:** plain Python again, plus one paragraph naming the faults drawers often leave.

Then it measures two things separately:
- how good the result looks, judged blind by two fresh reviewers;
- how many checkable faults each run left.

```
python3 bench/author/run.py all --out /tmp/bench/my-run \
  --runner 'claude -p --permission-mode acceptEdits --allowedTools Bash --strict-mcp-config'
```

A `claude -p` session can't stop to ask for permission, so the runner has to allow Bash up front, or no drawer can
run pxart or Python. `--strict-mcp-config` with no `--mcp-config` starts each session without your MCP connectors.

That one command runs every step:
- `prepare` writes one folder per session (`sessions/<id>/PROMPT.md` and `work/`);
- `draw` runs the runner in each folder, with the prompt on stdin;
- `score` counts faults (`faults.csv`) and packs the renders blind with `pxart review-pack --copies 2`, one copy
  of each pack per reviewer, in `my-run.reviewers/<brief>-<n>/` beside the run folder, with `REVIEW.md`: reviewer *n* gets copy *n* of each
  render, so the two copies' verdicts come from separate reviewers;
- `judge` runs the runner in each reviewer folder, and each reviewer writes `verdicts.json` there;
- `report` reads the verdicts back and writes `results.md`, listing any verdict it left out (a missing file, an id
  not in the pack, a score outside 1 to 5).

`--runner` is any command that reads a prompt on stdin and works in the current folder, as a fresh session each
time. `my-run/bin/pxart` runs this checkout's pxart, and `draw` puts it first on a pxart drawer's `PATH`, so it
uses the pxart that `score` measures (the other arms don't get it).

Each session also gets its own temp folder: `TMPDIR`, `TMP` and `TEMP` point at `work/tmp/` for a drawer and at
`<brief>-<n>.tmp/` beside a reviewer's folder. That moves anything a session makes through its tools' temp files.
The drawing prompt also says to keep previews in `tmp/`, never `/tmp`, but a session that writes to a literal path
such as `/tmp/p.png` still shares it with the others: only a sandbox per session stops that (see Isolation). Runs
prepared from 27 Dec on have that sentence in their prompt; the 26 Dec pilot's didn't. `score` doesn't count `.px`
files in `work/tmp/` as the drawing.

A run costs one session per drawing and two per brief to judge, so the default grid (the pilot: 2 briefs × 3
arms × 3 runs) is 18 drawing sessions and 4 reviews. Widen it with `--briefs`, `--arms` and `--runs`.

The steps also run one at a time, and the runner is optional:
- Without `--runner`, hand each `PROMPT.md` to a drawer yourself, started in that session's `work/` folder (the
  prompt's "this folder"), a pxart drawer with `my-run/bin` first on `PATH`; `score` reads whatever PNGs are in each `work/out/`, and
  names any that are missing.
- Hand each `my-run.reviewers/` folder to a fresh reviewer the same way.

`sessions.json` and `review/*.manifest.json` say which session is which arm. They stay in the run folder, and a
reviewer gets only its own reviewer folder. Once a brief is packed, `score` refuses to pack it again from changed
renders, so reviews can't be of art the fault counts no longer describe.

## Briefs

[`briefs.json`](briefs.json) holds six briefs:
- `walk`: a 4-frame side walk, 24x32;
- `lamp`: a street lamp by day and by night, with the flame staying lit;
- `knight`: a standing figure, 16x24;
- `grass`: a tile that repeats with no seam;
- `chest`: a prop;
- `slime`: a 4-frame bounce.

Each brief gives its palette as colours with suggested keys, and names the PNGs to deliver. A brief's `kind`
decides which faults it can have. The three arms' instructions are in the same file.

## Faults counted

`score` reads the delivered PNGs, so every arm is measured the same way:

| fault | what it counts |
|---|---|
| `missing`, `size` | an output that isn't there or can't be read; one at the wrong size |
| `off_palette` | an image with any opaque colour outside its palette (the night image against the night palette) |
| `half_alpha` | an image with pixels that are neither opaque nor clear |
| `identical` | consecutive frames (the loop's last into its first too) that are pixel-identical |
| `shuffle` | a walk whose feet (the lowest 6 opaque rows) keep their shape, once slid up to 3 px across or 2 up or down, in more than half of the frame-to-frame steps |
| `same_stride` | a walk whose frame *i* and frame *i*+n/2 have feet that look the same, colours and all (3 px or fewer differ): a viewer can't tell which leg leads, whether one leg leads both strides or both legs are one colour |
| `unlit` | a night lamp with under half the day image's light-coloured pixels |
| `holes` | a tile with any pixel that isn't opaque |
| `off_arm` | a pxart run that wrote no `.px`, or a plain run that did |

For pxart runs it also runs `pxart check` on every `.px` and counts files with a non-ASCII palette key.

## Results: the pilot, 26 Dec 2026

[`results/2026-12-26-pilot/`](results/2026-12-26-pilot/) has the setup:
- 2 briefs (`walk`, `lamp`), 3 arms and 3 runs each: 18 drawing sessions;
- the drawers and reviewers were fresh sessions of one model.

It was run with an earlier version of this bench, which differs from the current one in four ways:
- **The pxart prompt:** it pointed at `pxart help recipes` and offered `export --frames`. It now points at `help
  FORMAT`, `help DRAWING` and `render --plain`.
- **Copies:** each reviewer saw both copies of every render. Both copies now go to separate reviewers, one each.
- **Reviewer folders:** they sat inside the run folder, next to the manifests, so a reviewer that listed its parent
  folder could have unblinded itself. Nothing shows that one did.
- **Judge images:** they were scaled 4x.

The folder holds:
- what `report` reads: `sessions.json`, `faults.csv`, the verdicts (`<brief>.verdicts-<n>.json`) and the packs'
  manifests;
- every PNG the drawers delivered (`drawn/`) and every image the reviewers saw (`renders/`).

It keeps no `.px` sources, notes or logs.

| brief | pxart | python | instructed |
|---|---|---|---|
| lamp | 4.00 (runs 4.00–4.00) | 3.33 (runs 3.00–4.00) | 4.00 (runs 4.00–4.00) |
| walk | 3.17 (runs 3.00–3.50) | 3.17 (runs 2.50–3.50) | 3.50 (runs 3.00–4.00) |

A run's score is the mean of 4 verdicts: 2 reviewers × 2 copies. But each reviewer scored both copies of a render
the same (36 of 36), so in effect each run has 2 independent verdicts. The two reviewers gave the same score to every
lamp render (9 of 9), and to 4 of 9 walk renders. They were within a point on all 18.

**What it shows:**
- **Quality:** no difference between the arms that 3 runs can tell from noise.
  - On the lamp, every pxart and instructed verdict was a 4. Two of the three python runs scored 3, so python sits
    0.67 lower.
  - Across the six arm-and-brief cells, runs of one setup spread with a pooled sd of about 0.41. At that spread,
    3 runs per arm can only show a gap of about 0.9 points, and 5 runs about 0.7. A gap of 0.5 needs about 11 runs
    per arm per brief (two-sided, 5% level, 80% power).
  - So the lamp gap is a hint at most, and the walk shows nothing.
- **Faults:** no arm left an off-palette colour, a half-transparent pixel, a wrong size, identical consecutive frames,
  a shuffle or an unlit lamp. Every run met the brief's palette and size.
- **`same_stride`:** the one fault that did show up, in 5 of 9 walks: 2 of 3 pxart runs, 2 of 3 python, 1 of 3
  instructed, 6 frame pairs in all. In each, a walk's "other leg forward" frame looked like the first leg-forward
  frame, or one passing frame like the other.
  - Most of these pairs have both legs in the brief's one trouser colour (`p`). The brief offers no far-leg shade,
    so the swap doesn't show.
  - Either way, a viewer can't tell which leg leads. pxart's tools didn't flag it: `check` passes these files.
- **`anim`'s `steps:` line** measures something related the other way round. It compares strides by shape, and a
  *low* figure there is a healthy walk. A walk can score low on `steps:` and still have `same_stride`.

**What it doesn't show:**
- Arms can't be told apart at 3 runs. The full grid (6 briefs × 2 or 3 arms) needs 5 runs for about a 0.7-point
  difference, or about 11 for 0.5. That's 60 to 200 drawing sessions.
- The faults pxart is expected to catch (off-palette, identical frames, a darkened lamp) didn't happen in any arm.
  The briefs spell out the palette and say to keep the lamp lit, so this pilot can't say pxart cuts those faults.
- One model drew and judged everything. Ratings from people, or from another model, may differ.

So of the three statements the bench exists to make, the pilot supports neither "pxart improves quality" nor
"pxart cuts checkable faults by N". At this size it can say only that no difference was shown, with the spread above.

## Isolation

A drawer or reviewer works in a folder on the same disk as everything else in the run. A session that reads
outside its folder could see other sessions' work, the instructed arm's fault list, `sessions.json` or the
manifests. The bench keeps reviewer folders out of the run folder and tells every session to stay in its own.

For a run where that matters:
- give `--out` outside any checkout, such as `/tmp/bench/my-run`;
- use a `--runner` that sandboxes each session to its folder, such as a container per session.

`score` also counts `off_arm`: a pxart run that wrote no `.px`, or a plain run that did.
