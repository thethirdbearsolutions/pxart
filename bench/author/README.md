# The authoring bench: does pxart change what a model draws?

This bench gives the same drawing brief to fresh model sessions in different arms:
- **pxart:** draw with pxart;
- **python:** draw with plain Python and Pillow;
- **instructed:** plain Python again, plus one paragraph naming the faults drawers often leave.

Then it measures two things separately:
- how good the result looks, judged blind by two fresh reviewers;
- how many checkable faults each run left.

```
python3 bench/author/run.py all --out runs/my-run --runner 'claude -p --permission-mode acceptEdits'
```

That one command runs every step:
- `prepare` writes one folder per session (`sessions/<id>/PROMPT.md` and `work/`);
- `draw` runs the runner in each folder, with the prompt on stdin;
- `score` counts faults (`faults.csv`) and packs the renders blind with `pxart review-pack --copies 2`, one copy
  of each pack per reviewer, in `my-run.reviewers/<brief>-<n>/` beside the run folder, with `REVIEW.md`;
- `judge` runs the runner in each reviewer folder, and each reviewer writes `verdicts.json` there;
- `report` reads the verdicts back and writes `results.md`, listing any verdict it left out (a missing file, an id
  not in the pack, a score outside 1 to 5).

`--runner` is any command that reads a prompt on stdin and works in the current folder, as a fresh session each
time. A run costs one session per drawing and two per brief to judge, so the default grid (the pilot: 2 briefs × 3
arms × 3 runs) is 18 drawing sessions and 4 reviews. Widen it with `--briefs`, `--arms` and `--runs`.

The steps also run one at a time, and the runner is optional:
- Without `--runner`, hand each `PROMPT.md` to a drawer yourself; `score` reads whatever PNGs are in each
  `work/out/`, and names any that are missing.
- Hand each `my-run.reviewers/` folder to a fresh reviewer the same way.

The two copies of a render in a pack have the same pixels (other ids and bytes), so a reviewer can pair them by eye;
the copy agreement figure says the reviewer is consistent, not that the art is clear.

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
| `shuffle` | a walk whose feet (the lowest 6 opaque rows) keep their shape in every frame |
| `same_stride` | a walk whose frame *i* and frame *i*+n/2 have feet that look the same, colours and all (3 px or fewer differ): a viewer can't tell which leg leads, whether one leg leads both strides or both legs are one colour |
| `unlit` | a night lamp with under half the day image's light-coloured pixels |
| `holes` | a tile with any pixel that isn't opaque |

For pxart runs it also runs `pxart check` on every `.px` and looks for non-ASCII bytes.

## Results: the pilot, 26 Dec 2026

[`results/2026-12-26-pilot/`](results/2026-12-26-pilot/) has the setup:
- 2 briefs (`walk`, `lamp`), 3 arms and 3 runs each: 18 drawing sessions;
- the drawers and reviewers were fresh sessions of one model;
- the pxart arm's prompt then pointed at `pxart help recipes` and offered `export --frames` for the PNGs. It now
  points at `pxart help DRAWING` and `render --plain`, which writes the file names a brief asks for.

It holds the results table, the fault counts, the verdicts (`<brief>.verdicts-<n>.json`), the packs' manifests and
every render the reviewers saw. These renders were scaled 4x; `score` now scales them so each is at least 192px tall.

| brief | pxart | python | instructed |
|---|---|---|---|
| lamp | 4.00 (runs 4.00–4.00) | 3.33 (runs 3.00–4.00) | 4.00 (runs 4.00–4.00) |
| walk | 3.17 (runs 3.00–3.50) | 3.17 (runs 2.50–3.50) | 3.50 (runs 3.00–4.00) |

Reviewers gave both copies of a render the same score every time (36 of 36), and the two reviewers were within a
point of each other on every item.

**What it shows:**
- **Quality:** neither arm changed it by more than the spread between runs of the same arm. The largest gap, python
  against the other two on the lamp, is one run scoring 3 against 4. This matches what the blog posts found
  with one sprite per cell.
- **Faults:** no arm left an off-palette colour, a half-transparent pixel, a wrong size, identical consecutive frames,
  a shuffle or an unlit lamp. Every run met the brief's palette and size.
- **`same_stride`:** the one fault that did show up. In 5 of 9 walks (2 of 3 pxart runs, 2 of 3 python, 1 of 3
  instructed; 6 frame pairs in all), a walk's "other leg forward" frame looked like the first leg-forward frame,
  or one passing frame like the other. Some repeat the stride outright; in others both legs are one colour, so the
  swap doesn't show. Either way a viewer can't tell which leg leads. pxart's tools didn't flag it: `check` passes
  these files.
- `anim`'s `steps:` line measures something related the other way round: it compares strides by shape, and a *low*
  figure there is a healthy walk. A walk can score low on `steps:` and still have `same_stride`.

**What it doesn't show:**
- 3 runs an arm is enough to see the spread, not to tell arms apart. A difference smaller than about one point
  needs the full grid (5+ runs, 6 briefs). The spread here says how many runs that needs.
- The faults pxart is expected to catch (off-palette, identical frames, a darkened lamp) didn't happen in any arm,
  with the palette spelled out in the brief. So this pilot can't say pxart cuts them.
- One model drew and judged everything. Ratings from people, or from another model, may differ.

So of the three statements the bench exists to make, the pilot supports neither "pxart improves quality" nor
"pxart cuts checkable faults by N". At this size it can say only: no difference shown, with the spread above.
