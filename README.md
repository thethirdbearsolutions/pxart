# pxart

Pixel art as text, with a linter and a build pipeline for sprite sets. A sprite is a small plain-text file (a
palette, then a grid of characters) that renders to PNG. Because it's text, git can diff it, an edit is a few
changed rows rather than a redrawn image, and pxart can check it for specific faults: a stray key, a repeated frame,
a gap in an outline.

Docs, tutorials and the command reference: **[pxart.thirdbearsolutions.com](https://pxart.thirdbearsolutions.com)**.

```
# a small face
k #3f2631
g #43e1b3
y #fee761

....kkkk....
...kggggk...
..kgyggygk..
...kggggk...
....kkkk....
```

What it's for:
- **Check:** `check` reports errors with a stable code and a line (`E_UNKNOWN_KEY` for a key not in the
  palette, `E_ROW_WIDTH` for a ragged row), and notes for the likelier slips: consecutive frames that are
  identical (an error under `--strict`), gaps in an outline (`--outline K`), and a sprite whose night comes from
  its palette file but leaves its own keys at their day colours. `anim` measures what moved in each frame once
  the whole-body bob is removed, so a walk whose feet never move shows up as a number.
- **Diff and edit:** `diff` shows what changed between two versions. Commands like `set`, `recolor`, `shift`,
  `flip` and `paste` edit a file in place, so a change is a text diff you can review, not a redrawn image.
- **Recolor a whole set:** palette files shared by every sprite, `@variant` recolors, and `palette --derive-from`
  to build a dusk or night across a set with its lamps kept lit.
- **Build and export:** compose sprites across packs, lay out scenes from text tilemaps, and export to Aseprite,
  Tiled, plain PNG frames or a pixel font. [`js/px.ts`](js/px.ts) draws `.px` in a browser, so a game can ship
  the text instead of PNGs; [`bench/load`](bench/load/README.md) measures when that loads faster (on slow links)
  and when it doesn't.

**What it doesn't do:** it doesn't make the drawing better. In the tests on the
[blog](https://pxart.thirdbearsolutions.com), and in this repo's [authoring bench](bench/author/README.md), sprites a
model drew with pxart scored about the same as sprites it drew with plain Python and Pillow: no gap between the
tools that could be told from the differences between runs of the same setup. Use pxart to
catch and fix specific faults, keep a set consistent and get it into a game. Don't expect it to raise the art.

When you do draw with it, `render` shows a preview with a pixel grid and coordinate rulers, and `anim` and
`onion` show what moved between frames. When the feet stay put and only the body above them moves (an idle
breathing), the strip shows that instead of lighting up the legs.

## Install

```
pip install git+https://github.com/thethirdbearsolutions/pxart
pxart -h
```

It's also a single file: `python3 pxart.py -h`, with [Pillow](https://pypi.org/project/pillow/)
as the only dependency. Exporting fonts also needs fontTools and brotli:
`pip install fonttools brotli`.

## Examples

[`examples/`](examples/README.md) shows each major feature as `.px` sources beside the
images they produce: checking, import, palette variants, export, composing across packs,
tilemaps, animation and drawing commands. If you already have sprites, its "Start here" has a short path.

<img src="examples/06-scene/glade-dusk.x2.png" width="320"> <img src="examples/05-compose/dock-dusk.x4.png" width="320"> <img src="examples/02-animation/walk.gif" width="190">

## Format

- **Palette:** one line per key: a single character, then `#rrggbb`, `#rrggbbaa`, or
  `transparent`. `.` is always transparent and needs no line. Keys can be any printable
  ASCII except `# @ . " \`.
- **Grid:** rows of palette keys, all the same width. The sprite's size is the grid's
  size; nothing is declared or counted.
- **Comments:** lines starting with `#`. A comment right above a line is that line's (a key's
  comment); a file's header is the comments above `pxart 1`, or separated from its first line by a
  blank line. A comment after the value on a key, `pxart 1`, `@palette`, `@anim`, `@frame`, `@variant`,
  `@still` or `@ramp` line (`k #2b1d32  # outline`) is an error that names the comment and the line without it.
- **Version line (optional):** a first line of `pxart 1`.

### Frames and animation

Several grids can live in one file. Name each with `@frame`. A frame id is a path, and
frames that share a parent path form an animation:

```
pxart 1
@palette dungeon.px
@anim walk/down direction=pingpong ms=125

@frame walk/down/0
..kk..
.kggk.
@frame walk/down/1 ms=250
..kk..
.kgrk.
```

- **`@anim`:** sets a group's `direction` (`forward`, `reverse`, `pingpong`,
  `pingpong_reverse`, the same words Aseprite uses), `repeat` and default `ms`. `repeat` means what it does in
  Aseprite: N plays, and for a pingpong N one-way passes (`repeat=1` plays 0 1 2 3 and stops, `repeat=2` 0 1 2 3 2 1
  0); 0 or none loops forever.
- **`@frame … ms=`:** overrides the duration for that frame.
- **`pivot=x,y`** on `@frame` or `@anim` (optional; a frame's own wins): the frame's anchor
  pixel from its top-left, say the feet. `anim` and `onion` line frames up by pivot instead
  of bottom-centre, and `export` writes it (`--aseprite` as Aseprite's own slice keys,
  `--frames` as `pivots.json`). `anim-set hero.px:walk pivot=8,23` sets it. `flip`, `rotate` and `transpose` move a pivot with its pixel
  (x -> w-1-x); across an even width a note says that a pivot meant as the point between the two middle pixels ends
  1px off it, since pivots are whole pixels.
- **`anim-set`** writes both: `anim-set hero.px:walk/down ms=125 direction=pingpong`
  updates (or adds) the `@anim` line, and `anim-set hero.px:walk/down/1 ms=250` sets one
  frame's `ms` (or `pivot`). Only that line changes; `ms=` with no value clears it.
- **`@palette file.px`:** imports keys from a palette-only file, so a whole sprite set
  shares one palette. Keys defined locally win. A path inside a file (`@palette`, a map's
  legend) is read from that file's directory; a path typed on the command line (`--match`,
  `--palette`, `--labels`, ...) from the current directory, and an `E_FILE` says so.
- **`@variant night`:** followed by key lines, defines a recolor, rendered with
  `--variant night`. A variant a sprite gets only from its `@palette` can't know the
  sprite's own keys and leaves them at their base colors (a white wick at dusk): every
  command that renders it prints a `WARNING` naming them, `check` says so too, and
  `palette wick.px --variant dusk --derive-from base --match pal.px --keep-lit M,m` gives the
  sprite a dusk of its own, fitted to the palette's, with its lights kept lit: the WARNING
  prints that command, the lights inferred from the file's other variants (a key one leaves at
  base or brightens: `M left at base in night`), and `--match` the import that has the variant. When that import's
  variant recolors fewer than 2 keys, there is nothing to fit, and it prints the by-hand `palette wick.px --variant
  dusk --add 'W=#rrggbb'` instead, a light listed in its base color. When the sprite has a `@variant night` of its own as well (`compose`
  and `crop` write one for a lamp they copy), `check` names the drawn keys neither night colors, and prints the
  derive with an `--add` for each key that local night recolors and `--keep-lit` for each it relists in its base
  color (imported keys too), so every line it has keeps its color; `--match` names the import the night comes from,
  and when that night recolors too few keys to fit, the note gives the by-hand `--add` instead.
- **Slots, `f #e0ac69 | #f5cfa0 | #c68642`:** a key's alternatives, for a game that
  recolors sprites at runtime. The first is the key's base color, the one every command
  draws and exports; `render`/`sheet --slots 6` show combinations, and `export --indexed
  keys.json` writes the frames as key grids with the palette and its slots. A `@variant`
  gives a slot one color or a list, one per slot color. `pxart help slots` has the rules
  and the JSON shape.
- **Ramps, `@ramp bark k b B`:** a palette line naming keys from dark to light, so a tool or a
  command knows which keys make one material. The key options of `palette`, `shade`, `mask` and `paste` take `@bark` for
  its keys, mixed with keys too: `--keep-lit @lumen,q`, `--lamplit @spill@0.42`, `shade --ramp @bark`. A
  `@palette` file's ramps are imported (a file's own ramp of the same name wins); `palette FILE`
  lists them; `palette --remove` takes a removed key out of the file's ramps, a rename in
  `recolor` follows, and `--extract-to` and `extract --inline-palette` carry them (the latter with all
  their keys). A ramp's name typed without its `@` is refused rather than read as keys. `@ramp` goes among the base
  key lines, not a `@variant`'s. A ramp's
  keys must be in the palette (`E_UNKNOWN_KEY` at its line). px.ts reads them as `doc.ramps`.
- **`@still ui/life`:** a frame group that isn't an animation, one group a line (`@still grass` and `@still path`,
  not `@still grass,path`); top-level frames are no animation and need none. `@still *` marks every
  frame, top-level ids included (a parts file). `anim-set ui.px:ui/life --still` writes it
  (`--no-still` removes it, and a plain `ui.px` means `*`); `new ui.px:ui/life/0 --still`
  starts a still group.

Any command that takes a file also takes `file.px:walk/down` (a whole group) or
`file.px:walk/down/0` (one frame), and
`file.px:walk/` the group alone when a frame's id is `walk` too (`check` notes such a clash and prints the
`frames file.px --rename walk/ walk-anim/` that ends it); `'file.px:*'` (quoted for the shell) is every frame, as a
plain `file.px` is. Pixel coordinates need you to say which frames they go to, so on a file of several frames `set`,
`fill --region`, `line`, `rect`, `poly`, `ellipse`, `arc`, `flood`, `paste --at`, `mask --keep`
and a `--region` of `shift`, `recolor` or `shade` (or `recolor --circle`) want one of these, and the `E_SELECT` lists
the frames. An edit that changes several frames names them before `wrote` (all of them, up to 8): `edited 16 frames:
walk/down/0, walk/down/1, walk/down/2 and 13 more`. A file with one unnamed grid calls it by the file's
name (`ant.px:ant`, as `frames` lists it); writing a named frame into it (`compose -o
ant.px:ant`), `dup ant.px:ant idle/0` or `frames ant.px --rename ant ...` first turns the grid into `@frame ant`
(with a note; a file name that can't be an id is an error). In zsh write `"${F}:walk/down"`:
`"$F:walk/down"` applies a modifier, and a missing input like `hero.pxalk/down` is
reported as that mistake. Negative numbers and coordinates are typed as they are, after a flag too:
`mask lamp.px --keep-circle -10,-8,34`, `rect hero.px:idle/0 k -2,-2,5,5`, `scene --anchor -8,4`. Any other
value starting with `-` (the key `-`) goes after `=`, `--keep-lit=-,k`, and the error says so.

### Errors

Every problem in a file is reported at once with a stable code and a location:

```
hero.px:14: E_UNKNOWN_KEY (frame walk/down/1, row 2, x=[3]): keys 'q' aren't in the palette
```

Every error line starts with the command (`ellipse: E_BAD_ARG: ...`), and one that fails
on an input file also says which input:

```
compose: layer 2 (parts.px:hat): parts.px:4: E_ROW_WIDTH (frame hat, row 1): row is 1 wide, ...
```

A command that fails prints no notes or WARNINGs: they describe the write it was about to
make, and nothing was written. A command that writes into a directory that doesn't exist makes it and
says so: `created out/`.

Unknown `@sections` are kept as-is, where they are: a command that rewrites the file keeps each one, with the lines under it, below the frame it followed (wherever that frame moves), or else above the `@` line that followed it; one that ends the file stays last. `check` notes each at its line (naming the section it may be a typo for, `@anmi` or `@animation` for `@anim`; a known name with another word of 3 or more letters before or after it, a game's `@frameset` or `@keyframes`, is its own section, not a typo; a doubled letter, `@framess`, is still a typo), or rejects it with `--strict`. A sprite's `check` also notes a near miss in a palette file it imports (`palette pal.px line 24: unknown section @varient`), and `--variant night` failing on such a file names that line (or, when the sprite has a night of its own, a `WARNING` says that night leaves those colours out). Every other command that reads a file and succeeds prints a `WARNING` at the line of each of that file's own near misses (a misspelt `@frames walk/right/2` isn't drawn, played or edited; `extract` copies it as is), an unknown frame id or `@ramp` name that a near-miss line names (a ramp's in an imported palette file too) points at that line, and `E_NO_FRAMES` and `E_EMPTY_FRAME` name the unread section, typo or not, that took the grid rows; one above the palette that took its key lines is named by the first unknown-key error, which says to move it below the palette (a blank line doesn't end a section: the next `@` line does); one inside a `@variant night` block that took some of night's key lines is noted by `check` (a sprite's too, for its palette file's), and `render`, `sheet` and `anim --variant night` warn, naming the keys night doesn't draw in the colours they give (`check --strict`'s error says so too, and an edit that rewrites the file warns that those lines stay unread). Any `@` word is a section, `@hit-box` or `@hit.box` too (a bare `@` gets no note, though `--strict` fails it and the hint above names it), and is noted like any other. Commands that only look through a folder for files importing a palette don't warn about those files.

## Commands

`pxart help recipes` walks through seven workflows end to end, command by command: port a pack
and prove it lossless, merge packs with variants, build a dusk or night, slice a sheet, make a
scene from a map, check an animation's feet, stamp an overlay behind an animation. `pxart -h` is
a short overview: the format in a few lines and the commands by topic.
`pxart help all` has the full reference, `pxart help TOPIC` one part of it (FORMAT,
LOOKING, CHECKING, EDITING, DRAWING, CONVERTING, HELP, ERRORS), and `pxart CMD -h` (or
`pxart help CMD`) prints one command's part (`pxart poly -h`): its usage and a line or three
saying what it's for, its options one per line, then the details and heuristics, then a
see-also line naming the shared notes of the reference it relies on (EDITING, FORMAT:
selecting frames, ...) rather than repeating them. zsh users: write `"${F}:walk"`, not
`"$F:walk"`; `pxart -h` says so in a box. `compose` and `palette`, the two longest, open with a short list of rules
(a new OUT imports the layers' shared `@palette`; variants merge by name; ...) and examples;
`pxart help compose-rules` and `pxart help palette-rules` print only the rules.

- **Looking:** `render` and `sheet` draw a grey checkerboard behind each frame, so a dark outline and
  the transparent pixels both show (`--bg COLOR` for a flat backdrop instead), and `--silhouette [COLOR]`
  draws every pixel that draws in one color (`#2b1d32` unless given), at its own alpha, so the shape is all
  there is to judge, and a sheet of several candidates' silhouettes compares their shapes (with
  `--variant`, that variant's shape). `render` (`--png` also writes each single-frame `.px` at 1x, `FILE.png` beside it
  or in `--png DIR`, and prints the path, and a note for each file it skips (several frames, a selection) with the
  `export ... --frames DIR` that writes every frame and a `render ... --plain -o` for one, in the same folder and
  `--variant`; `--plain` writes one frame alone at its exact size, no grid,
  rulers or labels, to `diff` against a scene's PNG), `sheet` (a directory stands for every `.px` under it, sorted by
  path, and palette files are skipped with a note; `--exclude GLOB` leaves files out, `room.px`
  or a folder `wip`, in `check` and `stats` too; frames with one id from several files
  are labeled `hero:idle/0`, `beast:idle/0`; every cell is the largest frame's size, or
  with `--fit` each frame's own, rows as tall as their tallest, and a frame over 8x the median
  frame's area gets a note saying what it costs; `--align pivot` lines up
  each animation's frames by pivot, as `anim` does; `--rows group` puts each animation group
  on a row of its own, `--rows file` each input file; `--plain` draws no text at all on a fixed integer
  layout, PNG inputs placed unscaled, with `--with-1x` each frame's true 1x beside its scaled copy,
  `--cells cells.json` a sidecar of every image's rect, file and frame id, and `--ticks N` ticks
  in the gutter: a contact sheet for a visual test or a blind review), `anim` (one GIF, each
  frame at `--scale` with its 1x and 2x copies beside it in the same picture, playing as often as the group's
  `repeat` says (once for `repeat=1`, forever for 0 or none), plus a
  motion strip, frames in the order the group's `direction` plays them (a pingpong `0 1 2 3 2 1`, with a
  note); without `-o` it prints only the per-frame numbers, like `shift +0,-1 then
  72px (20%)` (the percent is of the frame's opaque pixels, or of both frames' when more changed, so never over
  100%; a pixel the shift pushes past the canvas edge counts as changed, so a pair reads the same both ways), and
  writes nothing; a file of several groups animates each on its own, a block of numbers per group (its
  top-level frames and `@still` groups left out, with a note), and
  `-o DIR` writes one GIF per group (`DIR/walk/down.gif`); "rows Y+ still" only when those rows are
  pixel-identical and the legs keep their shape in every frame (an idle; a walk frame
  whose legs happen to stay put reads as its bob, `shift +0,+1 then 23px`), and for the
  rise and the fall of one breath alike; a ground tile or a sparse overlay like falling
  snow that scrolls with wrap-around reads `shift -1,+4 (wrap)`; a walk or run (by its group's
  name) of 4, 6, 8... frames, played forward or reverse, ends with `steps: 4-7 against 0-3, mirrored: 27px differ
  (2%)`, each frame of its second stride against the matching frame of the first, mirrored for a front view, so a
  limp shows as a large number; a pingpong isn't two strides and gets none), `onion` (B over A drawn
  as a red silhouette, and a printed readout of how B's edges moved from A's, like `top -1,
  bottom +0`, for a 1px jump too faint to see, and the best shift, or for two different
  characters `different sprites: edges only`; `--feet N` or `--rows Y0-Y1` reads only
  that band, so a weapon swing doesn't hide the feet; beside the onion, the PNG paints the pixels its count is made of in
  pink, as `anim`'s strip does, so a lifted foot shows where it is; `--tint-a COLOR` picks the
  silhouette's color and `--fade-a` draws A faded instead; `--variant night` draws both at night, so a halo lit only
  then counts),
  `scene` (.px/.png items at x,y, negative allowed, on a 96x64 scene unless `--size` or `--map`
  says otherwise, pixels past its edge cropped with a note; a `--size` smaller than the map keeps its
  top-left, and `--anchor center` (or `top`, `bottom-right`, ...) keeps that part instead, `--anchor
  176,80` centres on that point (a camera on the hero), with a note saying which pixels in place of the crop counts (an item wholly outside the window is named); items are mirrored with a `+h`/`+v` suffix as in
  `hero.px:walk/0+h@3,4`; `--variant V` recolors the whole room but not the `--bg` backdrop, and on the default
  (`#472d3c`, a day color) a note says how many pixels of it show; a crop count counts each pixel once, however
  many layers cover it; `--tint '#10183080'` lays
  a translucent color over the finished scene for night; an item or legend entry ending in
  `%base` keeps its base palette, a lamp in a night room; `--bg transparent` works, as
  does `transparent` anywhere a color is typed), and `tint`, which does the same to a PNG.
  `--dry-run` on `render`, `sheet`, `anim`, `onion` and `scene` prints the readout (notes and
  WARNINGs too) and each output's size and layout (`sheet.png: 700x174 px, 5 frames in one row,
  every cell 128x128 ...`) and writes nothing, saying `(dry run; nothing written)`; `-o` may
  then be left off. An image over 4096 px on a side or 16M px gets a `WARNING`, dry run or not.
- **Maps** (`scene --map`): a legend line is `<char> <path>`, and the rest of the line
  is the path, so a pack folder with spaces works as is (quotes optional). A legend
  entry that can't load is an error at its legend line. A `#` line before the rows is a
  comment unless it is exactly `# FILE.px[:frame][%variant]` or `# FILE.png` (or a
  quoted path), which makes `#` a map char (a wall row `####`); `check` and `scene` note
  it. A line `---` after the rows starts another layer of rows over the same legend (a
  tile and a sprite in one cell); later layers draw on top, and `.` is empty. Each item
  draws from its cell's top-left, so a prop bigger than a tile hangs right and down; a
  legend entry ending in `+b` (`+hb` with a flip) stands it on its cell instead,
  bottom-aligned and centered (`L props/lamp.px+b`). `pxart help LOOKING` has a worked map.
  `compose --map room.map -o room.px` builds the map's room as a `.px` frame instead of a PNG,
  with compose's palette, `--rekey` and `--variant-map` rules; it renders as `scene --map` does,
  pixel for pixel, in every variant. A new OUT's header says how it was made (`# composed by:
  pxart compose --map room.map -o room.px`, paths from its folder), so a variant `WARNING` about
  it can offer composing it again once the map's sprites have that variant.
- **Autotiles:** `autotile island.map --set tiles.px:shore --land L -o isle.map` replaces every
  `L` cell with the piece of `tiles.px:shore` that fits its eight neighbours, so a shore of any
  shape gets the right edges and corners. A piece is named for the neighbours that are land
  (`shore/n-e-ne`, `shore/none`; 47 pieces cover every shape, or 16 for a set without
  corners). A piece the set lacks is an error naming it and its first cell, and `--dry-run`
  lists every piece the map needs (exiting 1 when one is missing). Edit `island.map` and run it
  again; `isle.map`'s first line says how, and autotile won't take it as IN.
- **Checking:** `check` (format errors, size, off-palette colors, color budget, unused
  keys (not those a `@ramp` names: its shading tones); an empty `.px` is a warning, which `--strict` fails; a `@variant base` fails as `E_BAD_ID`, since `base` is
  the base palette's name (`%base`, `--variant base`) and its colors never draw; `.map` tilemaps too; `check crossover/` checks every `.px` and `.map` under it;
  notes Cyrillic/Greek/fullwidth letters posing as ASCII, a sprite's own keys that draw one color in the base and
  every variant (`k o #1b1420`) or as an imported key of another letter (`E as M`), maybe a slip though stand-in keys
  can share one on purpose, `@anim`/`@still` lines with no frames, a second `@anim walk`, `@still ui` or `@variant
  night` line, or a key a variant sets twice in other colors, naming the lines and which wins (`--strict` fails it as
  `E_DUP_SECTION`: pxart reads only a group's last `@anim` line, dropping the others' settings, and gives the `anim-set`
  that writes one line with them all; a variant's blocks read as one, a key's last line winning; a sprite's `check` also
  notes a key its palette file's variant sets twice, when the sprite draws that color; `anim` prints a `WARNING` at
  each `@anim` line whose timing it doesn't use (commands that line frames up by pivot or write pivots, `sheet --align
  pivot`, `onion`, `paste --align pivot` and `export --frames`, warn at one whose pivot a later line drops, and `export
  --aseprite`, `--tiled` and `--indexed` at one whose timing, or pivot where they write it, a later line drops; `render`
  uses no pivot), and `anim`, `render` and `sheet` at each variant color line they
  don't draw, naming the line they do), an `ms=` on a frame in no animation (top-level or
  `@still`, which nothing plays; `anim-set` says so too, and both print how to make it play), and neighbour frames of
  an animation that draw the same in every variant
  (`idle/1 and idle/2 are identical`, the wrap from last to first too when it loops: a
  repeated frame; a hold is one frame with a longer `ms=`, and the note gives the commands,
  or `--still` for a group that is icons), the last two of which `--strict` fails
  (`E_SAME_FRAMES`); a file `--strict` fails for any of these reads `FAIL`, not `ok`, on its own
  line too; `--outline K` (or `--outline kL` for several keys) notes each frame's
  outline gaps, the shape's edge pixels not drawn in K, with their coordinates
  (`hero.px:idle/0: outline 'k' has 3 gaps at (4,2) (11,7) (11,8)`), and agrees with what
  `outline --key K` draws (with `--min-alpha` as you gave it), so a frame it just outlined passes, and says when K
  is see-through in the base or a variant (`outline 'k' draws nothing in base (transparent there)`), whose render
  then shows no outline; `--headroom N` notes
  frames on their group's ground drawn fewer than N rows from the top (`fox.px:stand/0: 2 rows of headroom (want 8);
  to grow the canvas 6 rows up: pxart crop ...`, one `crop` of the whole group when its frames share a size), a
  standing frame that leaves a jump nowhere to rise, and `anim`
  prints a group's `vertical travel` and its headroom when its solid bottom edge moves; one line per file, the failing frames under it, and a
  summary like `6 files, 150 frames, 3 warnings`; `-v` for a line per frame; exits 1), `stats` (a directory too, as for `sheet`; `stats
  hero.px:idle/0%night --colors` lists the colors a variant renders, with their keys (`--variant night`: every frame's;
  a frame drawn only in keys lit at night says `bbox none (96 px drawn, all transparent in the base; visible in
  night)`), and `--at 3,4`
  one pixel's key and color in every variant), `diff A B` (renders pixel by pixel, one line per pair: how many
  pixels differ and where, exit 1 when they do, so a copy can be proved to render as its original;
  `diff town.px pack/ --labels pack/labels.csv` checks every frame against the pack's PNG its row names,
  `diff hero.px out/` against `out/<id>.png`, `diff town/ pack/ --labels pack/labels.csv` every frame of every
  `.px` under `town/` (`--exclude GLOB` leaves some out), and two other directories pair files by path; a transparent pixel
  matches any other unless `--strict-alpha`; `-o DIFF.png` draws A, B and the differing pixels in magenta
  side by side (of several pairs, the one that differs, named), or for several pairs `-o DIR` one picture per
  pair that differs; a size mismatch against a
  render or a scaled copy gets a note naming `render --plain`),
  `review-pack` (a blind review: `review-pack renders/ -o pack --copies 2` puts each PNG in
  `pack/<id>/image.png` under a random id, twice, its pixels re-saved without the source's metadata and
  every file given one time, so no folder name, file name or file time tells a reviewer which render is
  which, and two copies differ in bytes, size and compressed image data, though not in pixels (a reviewer that
  decodes them can pair copies: give them to separate reviewers); a label drawn into a render isn't hidden,
  so pack `render --plain` PNGs. It writes the map of ids to renders beside the pack as
  `pack.manifest.json`, to keep from the reviewer; `review-pack --score pack verdicts.json` reads the
  reviewer's `{"<id>": verdict}` back (an object verdict by its `"verdict"` field, text without case or
  spaces, numbers as numbers), prints each
  render's verdicts and the copies that disagree, `agreement: 5 of 6 render(s) judged in 2+ copies
  (83%)`, and, when the renders came from several folders (method-a/, method-b/), each folder's tally: a
  reviewer that changes its mind on the same picture is noise, not a finding),
  `frames` (`--rm`/`--move` print only what they did, and a move to where the frames
  already are says `already in place`; with a selector, `frames hero.px:walk/left` lists
  those frames, `--rm` removes them and `--after ID` moves them; removing a group's last
  frame removes its `@anim`/`@still` line; `frames hero.px:walk --copy-to beast.px
  [--after ID]` copies frames into another file, in order, with their ms, pivots and
  `@anim` line (a copy that lands as a still, a top-level id, drops its ms and keeps its pivot), under other ids with `--prefix wick/` or `--rename walk wick/walk`;
  `frames hero.px --rename walk hero/walk` renames a group in place, `@anim` and `@still`
  lines too, and is the rename there is no `rename` command for; a move puts the `@anim` lines
  in play order).
- **Editing:** `new` (a blank or filled frame, in a new or existing file; `new party.px
  --empty --palette palette.px` starts a file with no frames that imports a palette, for
  `frames --copy-to` to fill), `put` (`put hero.px:walk/1 < rows.txt` replaces one
  frame's grid with rows from stdin, with optional
  palette lines merged like `compose`'s; checked like a file, errors at stdin's lines,
  nothing written on an error, and only that frame's lines change), `fill` (a region or
  the whole frame with one key; `fill hero.px:walk/2 .` clears a frame), `flip`, `shift` (the pixels it leaves behind become `.`,
  or `--fill KEY`), `set` (`set hero.px:idle/0 . 16,10` erases one stray pixel and says `erased 1 px`; it and `fill`
  count what they paint, as the drawing commands do), `crop` (`crop hero.px:walk 0,-6,16,30 -o hero.px:walk` cuts
  every frame of a group in place to the same rectangle, its pivots moving with the art; one frame cut into another frame or file keeps its pivot the same way, and its ms (a replaced frame's own goes, with a note; a still gets none, with a note), each on its `@frame` line unless the `@anim` there gives it, with a note when it has none and takes the `@anim`'s), `recolor` (optionally within a region, or within circles: `recolor crate.px w=W d=D --circle -10,-8,20 --dither 4` repaints a
  lamp's dithered lit zone in one call, its centre off the frame if the lamp is; `'a<>b'` swaps
  two keys, quoted for the shell; `'a>b'` gives a's pixels a new key b in a's color, a
  rename when nothing keeps a, and onto a key already in a's color the error says `a=b`; the key moves of one call apply together, so none feeds
  another, and a key renamed away is free for another: `'a>b' 'b>a'` swaps two names; `'b>t' 't=#1e4548'` gives the new key
  its own color in the same call, and `--variant night` sets night's color instead of the base), `mask` (erase outside `--keep x,y,w,h` or `--keep-circle cx,cy,r`, with a
  `--dither N` edge; `--invert` erases the inside instead; both flags repeat, and the kept
  area is the union, so two lamps are one call; works on a rendered PNG too; `--keep-keys
  W,T,t` or `--drop-keys` mask a .px by key), `paste` (`+h`/`+v` mirror the source, as in
  `compose`; `--under` fills only the empty pixels; into an animation, `--align shift` moves the paste with the body's
  bob, frame by frame, as `anim`'s best shifts add up, where `--align bbox` would follow wings that stick out), `compose` (stack layers into a frame;
  `--dry-run` prints all it says, notes, conflicts and `--rekey`'s moves, and the diff of OUT it
  would write, a new OUT's every line, and writes nothing;
  a new frame lands after its animation; a new file gets the layers' whole palette, their
  shared `@palette` re-pointed when they all import the same one, so a later `shade` ramp
  finds its keys, or with `--used-keys-only` only the keys its frame uses; it also gets the layers' `@ramp`
  lines, following `--rekey` (when two layers give one name different keys, the first layer's wins and a
  note says so), and `--rekey` gives a ramp's undrawn keys free ones when other layers have their letters in other
  colors; an existing OUT gains the ramps of the keys copied into it, with those ramps' other keys (one whose
  letter OUT has in another color is left out with a note, or gets a free key with `--rekey`), but not a ramp
  whose name OUT already has; and a new OUT gets the
  comments on their key and `@variant` lines, each naming its file when there are several
  (`from keeper.px's @variant night, dusk here`; a `@variant`'s names only the files whose
  variant lines gave it keys, `the rest from pal.px's night`, and a line
  `# night: also from lamp.px's night` credits a file that gave it keys with no comment of its own), with the palette files' headers at the
  top; a key its file needs (drawn in other frames,
  named, or kept lit by a variant) that it has to leave out is a `WARNING`; it reports per
  source file, one line per reason, with what `--rekey` moved and why, and an `E_KEY_CONFLICT`
  offers the same moves; each variant colors only
  the layers whose file has it, a note says which stay at their base colors, and
  `--variant-map dusk=night,dark` merges several files' variants into one (it adds to the
  same-name lookup, never replaces it: OUT's night still reads each file's night); a plain OUT that
  exists keeps its palette, with a note, and `--replace` starts it as if new; `--under` draws
  the layers behind the frame that's there, in its empty pixels; a key a layer has in
  another color than OUT's is `E_KEY_CONFLICT`, one line per source file with free keys
  for it, and `--rekey` gives it those keys in OUT and leaves the source file alone, as it
  does for `crop`, `paste` and `frames --copy-to`; `--rekey` also gives free keys to a key
  two files have in one color but recolor differently in their variants, into a new file or
  an existing one (`frames keeper.px:walk --copy-to party.px --rekey --variant-map
  dusk=night` reads the keeper's night as party.px's dusk), and in a new OUT to a needed key
  it would leave out; a key OUT's variants would recolor is a `WARNING` of its own (for
  `paste`, `frames --copy-to`, and `compose` and `crop` into an existing file, a note after
  those WARNINGs says the `--rekey` they offer would give the pixels new letters, which a
  key-for-key copy of stand-in keys leaves off; for `paste` and `frames --copy-to`, keys from a file with no variants at
  all get one note instead of a WARNING each, since they have no colors there to lose);
  `--rekey o,r` moves only those keys, and `--rekey k=j,n=q` puts k and n on OUT's own j and
  q, with a `WARNING` where their variant colors differ; `--rekey girl.px:T=V` is for one
  source file's T only; a color two files share, alike in every variant, keeps the one key
  it got first), `dup` (copy a frame; or a group, `dup hero.px:walk/right walk/left`, with its frames' timing and pivots and its
  `@anim` line, except into a `@still` group, whose copies keep their pivots on their `@frame` lines; `flip hero.px:walk/left -o hero.px:walk/right` copies a group and flips the copy in one step, as
  `rotate` and `transpose` turn one; onto a group or frame that exists, `--replace` puts the copy in its place, and a `@still` group stays still; an animation takes the copied `@anim` line (or none, if the copied group has none), with a note and the `anim-set` command that puts its own line back), `anim-set` (timing), `palette
  --add` (with `--variant night` it sets keys in that variant, making it if needed;
  `--variant night --keep l,g` lets keys inherit the base colors; `--variant night
  --derive-from base --darken 0.35 --tint '#10183060' --keep-lit y,W` builds a whole night
  from the base colors, as `scene --tint` would, with the lamps still lit; `--lamplit f,g@0.42
  --lamplit m,n@0.2` then mixes those keys' derived colors toward their base colors under a warm
  lamp (base times `#ffc080`, or `:COLOR`), near ring and far, for the wood a lamp lights (it
  lifts a key only where the lamp beats what the darken and tint left: after a light darken a
  dim lamp darkens, and the summary names those keys); a derive writes its own command right above
  `@variant NAME`, `# derived by (from this file's folder): pxart palette pal.px --variant night
  --derive-from base --darken 0.55 ...`, so the file says how its variant was made and the line runs
  again from there with one flag changed, and the listing then names its keys by role (`kept lit: y;
  lamplit: f (0.6)`) while their colors are still the line's, and names those set since; `--match
  mossback.px%dusk` first maps each channel as another palette's base to dusk does (a fitted
  gain and offset: warm lights, blue shadows), and a key darker than a quarter is never
  brightened, by Rec. 709 luma (hue kept), unless `--lift-darks`; `--hoist l,g`
  moves a sprite's own keys into the palette file it imports; `--import pal.px` adds a
  `@palette pal.px` line to a sprite and drops its key lines pal.px has in the same colors, so it
  renders as before; `--order o,t,k` puts those key lines first, comments and all; `--harden` makes the see-through
  colors on FILE's own lines opaque (alpha 128 and up) or clear (a key then drawing nothing is erased and removed), as
  `from-png --hard-edges` does to a PNG, and `check`'s see-through note prints it; `--remove k,n` takes out keys
  no frame draws with (`--to j` repaints their pixels as j first; an imported key then goes from
  its palette file only when no other `.px` under the directory holding both, or `--in DIR`, uses
  it; on a palette file, a key sprites under its directory, and `--in DIR`, still use is refused
  unless `--to j`, which repaints them in those sprites too, or `--to .`, which erases them); `--comment k 'text'`,
  `--comment @variant night 'text'` and `--comment-header 'text'` write the comment above
  a key line, a variant or the file; `palette FILE` alone lists the keys with their comments, then what each
  variant recolors darker or brighter, relists in its base color and inherits, with its
  comment: `night: recolors (darker) k w; brightens y; relists unchanged: l g; inherits: e E q`;
  `--in DIR` says how many files under DIR import a palette file and draw with each key; any
  edit takes `-o OUT` for an edited copy, and `--dry-run` prints the diff it would make and
  writes nothing). Every edit, the drawing commands and `new`, `frames`, `dup`, `anim-set` and `compose` too, takes `--dry-run`: it prints
  what the edit says and the diff it would make, then `(dry run; nothing written)`. There is no undo: keep sprites in
  git, or edit a copy with `-o`. Edits rewrite only the lines
  that changed, keeping the file's blank lines and comments (`@anim` and `@still` lines go in one block above the
  frames, and the first edit that moves one there names it in a note; a rewrite that drops a second `@anim` line's
  settings, a color a repeated `@variant` sets twice or the comment above any of those warns, naming the lines), and an edit
  that changes nothing (`palette --add` of a color a key already has, too) says `no change` and leaves the file alone. `-o OUT` always writes the whole
  file: `flip hero.px:walk/0 -o out.px` is a copy of hero.px with that frame flipped, and
  an `OUT` in another directory gets its `@palette` lines re-pointed from there, so it
  imports the same palette file. `extract hero.px:walk -o walk.px` writes only the
  selected frames, with the same palette and imports (and their `@anim` lines, in the
  order of the frames' groups); `--inline-palette` copies the imported keys they use (and
  the variants' colors for them) into the file and drops `@palette`, so the hand-off
  renders the same with nothing beside it. extract writes a new file: onto one that exists it is an error
  (its frames would be lost), unless `--replace`; `frames --copy-to` adds to it instead.
- **Drawing** (for 32x48 heroes, 64x64 beasts and 256-wide layers, where typing every
  pixel is the bottleneck; each draws a palette key, or `.` to erase (`ellipse hero.px:idle/0 . 8,8,3,3 --fill` cuts
  a hole, and says `erased 37 px`), on `FILE[:SEL]`, clipped to the frame,
  and rewrites only the rows it changed):
  - `line hero.px:attack/2 W 3,40 28,12 --width 2`: Bresenham, no doubled corners.
  - `poly … x,y x,y x,y … [--fill]`: a closed polygon from line's pixels (filled by nonzero
    winding, so a star is solid).
  - `rect … x,y,w,h [--fill]`, `ellipse … cx,cy,rx,ry [--fill]` (clean, symmetric pixel
    ellipses; `.5` centers and radii for even sizes, or
    `--box x,y,w,h`, the pixel box as `rect` takes it, with no half pixels at all), `flood … x,y [--diagonal]`.
  - `arc … cx,cy,r a0,a1 --width 3`: a smear or swoosh (degrees, 0 = right, counter-clockwise).
  - `shade hero.px:idle/0 --ramp XxcCw --keys c --light nw`: re-shades a material with a
    darkest-to-lightest ramp. Each pixel's tone comes from its outward normal against the
    light, fading to the base tone `--strength` px in from the edge: banded, deterministic,
    no noise (`--dither` for an ordered blend at band boundaries, `--preview p.png` to look
    first; `--region` repaints only inside it, shaded as part of the whole material, so its
    border is no edge).
  - `outline beast.px:idle --key o --lit m`: an outline around the shape (or `--inside` on
    its edge), pixel-perfect by default (`--corners` keeps square corners), and selective:
    the edges facing the light get the lighter `--lit` key (`--preview p.png` as for shade).
    It notes when most of a frame's edge is already as dark as a dark K (the art's own line, which an outline
    outside doubles into a 2px rim; `--inside` draws on it instead).
  - Both print only the pixels they changed, by the key they got: `changed 41 px: 29->C, 12->X`.
  - `rotate FILE 90|180|270` and `transpose` turn path tiles into their edges and corners
    (then re-light with `shade` and `outline --lit`, since the light turned too).
- **Converting:**
  - `export --frames DIR` writes one PNG per frame. `export town/ --frames out/` exports every `.px` under
    `town/` (several files and directories, `--exclude GLOB` as for `check`); an id two files share, or two
    that differ only in case (one file on macOS), is an error rather than one PNG replacing another, and
    `--prefix-file` ids them `roofs/roof-red`.
  - `export --aseprite x.json` writes a sprite sheet and JSON with frameTags (and pivots as
    `meta.slices`, the shape Aseprite's own export uses). A frame in no animation (an icon in a `@still`
    group, or a top-level frame) keeps a `duration`, since Aseprite's JSON gives every frame one, and is
    marked `"data": "still"` (pxart's own field; a reader that doesn't know it skips it), so a loader can tell it
    from a frame meant to show for that long.
  - `export --indexed keys.json` writes each frame as rows of palette keys, with the palette, its slots and
    variants, for a game that recolors at runtime (`pxart help slots`). A frame in no animation has no `"ms"`:
    the same frames `--aseprite` marks still.
  - `export --tiled x.tsj` writes a tileset with tile animations, each whole group's frames in the order its
    `direction` plays them (a pingpong `0 1 2 3 2 1`; a part of a group in file order), since a Tiled animation is a
    list that loops forever. The animation sits on the group's first tile in the file (the one a `.map` names),
    with a `pxart_repeat` property when the group has a `repeat` (Tiled can't stop one, so the game does, on the
    last frame played) and `pxart_direction` when it isn't forward. For a pingpong, `pxart_repeat` counts one-way
    passes, as Aseprite does: `0 1 2 3` is one, so `repeat=2` plays `0 1 2 3 2 1 0`. A part of a group plays
    forward as selected and gets neither.
  - `export font.px --font font.woff2` (or `.ttf`) writes a pixel font: each frame is a glyph
    named for its character (`A`, `zero`, `period`, `uni00A0`), its width the advance, and
    its pixels one seamless outline. An `@font` section sets the metrics (baseline, units
    per pixel, family, weight) and an `@kern` section or `--kern FILE` the kerning, lines
    of `LEFTS RIGHTS PX`; a pair kerned until its glyphs touch is refused. It needs
    fontTools and brotli: `pip install fonttools brotli`. `pxart help fonts` has the details.
  - `export harbor.px:cobble harbor.px:water --tiled t.tsj` exports only those frames
    (selectors of one file add up), so a tileset can leave out the big props.
  - Frame and tile ids count over the exported frames with each animation group
    contiguous, groups in order of first appearance, and all top-level frames together as
    one group. A file that already keeps each group together gets ids in file order;
    otherwise a frame moves up to its group (`a/0 b/0 a/1` gives `a/0 a/1 b/0`).
  - `palette --export x.gpl|x.hex` writes the palette; `palette hero.px --extract-to pal.px`
    writes it as a palette file for `@palette`, variants included, with the comments on its
    key and `@variant` lines (and a palette file's header), and `--repoint` then makes
    hero.px import it.
  - `from-png` converts a PNG to a sprite; `from-png Walk.png --grid 16x16 --by cols --names
    walk/down,walk/up,walk/left,walk/right -o boy.px` slices a sheet into frames, a group per
    column (or row), skipping empty cells. `from-png x.png -o boy.px:walk/9` adds
    one frame to boy.px under that id. Two PNGs one run would give one id (two packs'
    `tile_0002.png`) are an error rather than one replacing the other; `--prefix-dir` ids them
    `dungeon/tile_0002` and `creatures/tile_0002`. Loose PNGs take names from `--names a,b,...` (one per
    PNG) or from the CSV a pack ships: `--labels dungeon/labels.csv` names each PNG by its row's
    `proposed_name` (`--label-col`, `--file-col` pick other columns).

## Drawing .px in a browser: js/px.ts

[`js/px.ts`](js/px.ts) is a TypeScript reader for `.px`, with no dependencies, for drawing sprites
in a web page or a game without shipping PNGs. It reads palettes, variants, frames, `@palette`
imports and `.map` files, and gives each frame as RGBA bytes, an SVG, or a canvas drawing. It is
TypeScript: node 22.18 or newer runs it as is, and a page loads it through your bundler (esbuild, Vite, tsc),
since browsers don't run `.ts` files:

```ts
import { resolvePx, paletteFor, frameRgba } from './px.ts';

const texts = { 'hero.px': heroText, 'palette.px': paletteText };
const doc = resolvePx('hero.px', (path) => texts[path] ?? null);
const { width, height, data } = frameRgba(doc.frames[0], paletteFor(doc, 'dusk'));
ctx.putImageData(new ImageData(data, width, height), 0, 0);
```

`doc.ramps` maps each `@ramp` name to its keys, dark to light (its imports' ramps too), for a
game that lights or recolors a whole material at once.

For a game that recolors at runtime, px.ts keeps each slot's colors (`doc.slots`, and `slotsOf(doc,
variant)` as a variant draws them). `paletteFor(doc, variant, { f: 2 })` picks slot colors by index, as
`render --slots f=2` does, and `mixPalettes(day, dusk, 0.4)` blends two palettes key by key, for a
light that changes by the minute:

```ts
const dusk = mixPalettes(paletteFor(doc), paletteFor(doc, 'dusk'), 0.4);
const villager = paletteFor(doc, 'night', { h: 1, f: 3 }); // other hair, other skin, at night
```

pxart.py is the reference: px.ts draws every frame and variant of `examples/` byte for byte as
pxart.py renders it, each slot color picked alone too (`tests/test_px_ts.py`, run in CI on every pull
request and every push to `main`). Maps are checked by the website's tests, not here. It doesn't validate, so check a file
with `pxart check` before you ship it.

## Prior art

pxart's grid-plus-keyed-palette format is close to XPM2 without its header. It sits in
the same family as the sprite formats of
[PuzzleScript](https://www.puzzlescript.net/Documentation/objects.html),
[MakeCode Arcade](https://arcade.makecode.com/developer/images) and Bitsy.
[PixTXT](https://github.com/Fantety/PixTXT) (MIT) is the nearest standalone format.
pxart's optional version line, built-in transparent `.`, located error codes, palette
variants and lenient handling of unknown sections all come from it.

## License

MIT
