# 02 · Animation

You'll look inside a hero's walk and his idle breathing, play both as GIFs, and use
pxart's numbers to check that each frame moves the way you meant it to.

![the hero walking toward you](walk.gif) ![the hero standing and breathing](idle.gif)


## The idea

One `.px` file can hold many pictures. Each is a *frame* with a name, like
`walk/down/3`: frame 3 of the *group* `walk/down`. An `@anim` line turns a group into an
animation, with how long each frame shows and where the character's feet are. From
[`hero.px`](hero.px):

```px
@anim idle/right ms=240 pivot=23,47
@anim walk/down ms=110 pivot=12,31
```

Then each frame starts with an `@frame` line, followed by its grid of letters, like the
sprites in [01 · Format basics](../01-format). pxart plays the frames in number order.


## Before you start

From this folder, copy just the source files into a new folder of your own and go
there. The commands below then make every output fresh, and print exactly what's shown
here:

```sh
mkdir -p ~/pxart-02
cp hero.px hero-palette.px ~/pxart-02/
cd ~/pxart-02
```

`~` is your home folder, and `-p` keeps `mkdir` quiet if the folder is already there.
The [examples README](../README.md) says how to make `pxart` a command you can type.


## Step 1: Read the animation lines

Open [`hero.px`](hero.px) in a text editor. Near the top are the two `@anim` lines above.
What they say:

- `ms=110`: each walk frame shows for 110 milliseconds, about nine frames a second.
- `pivot=12,31`: the pixel under the hero's feet, counted from the frame's top-left
  corner, which is 0,0. x grows to the right and y grows *down*, so in a 24x32 walk
  frame, 12,31 is the middle of the bottom row. pxart lines frames up on this pixel.

Further down, one frame changes its own timing:

```px
@frame idle/right/0 ms=400
```

The first idle frame stays up for 400 ms instead of the group's 240, a little pause
before each breath.


## Step 2: See every frame

`sheet` lays frames out side by side on one PNG, each labeled with its name:

```sh
pxart sheet hero.px --fit --rows group --align pivot --scale 4 -o sheet.png
```

- `--fit` gives each frame a cell its own size. The idle frames are 48x48 and the walk
  frames 24x32, so the default (every cell as big as the largest frame) would waste room.
- `--rows group` starts a new row for each group.
- `--align pivot` lines up a group's frames by their pivot, so you can see the body move
  up and down from frame to frame.
- `--scale 4` draws every pixel as a 4x4 block.
- `-o sheet.png` is the output file.

![every frame of both animations, one group per row](sheet.png)


## Step 3: Play the walk

`anim` turns a group into a GIF. `hero.px:walk/down` means "the `walk/down` frames of
`hero.px`": a colon, then the group.

```sh
pxart anim hero.px:walk/down -o walk.gif --scale 6
```

The GIF shows the walk at 6x, with 1x and 2x copies beside it so you can also see it at
the size a game would draw it:

![the walk GIF](walk.gif)

`anim` also writes [`walk.strip.png`](walk.strip.png) and prints one line of numbers per
frame. The next step reads them.


## Step 4: Read the walk's numbers

Two of the lines `anim` printed:

```text
  walk/down/0                110ms  vs walk/down/7: shift -1,+1 then 72px (20%) (no shift: 260px) (over drawn: 40px, contrast 59/255)
  walk/down/1                110ms  vs walk/down/0: shift +0,+1 then 30px (8%; 4 past the edge) (no shift: 205px) (over drawn: 16px, contrast 60/255)
```

Each line compares a frame with the one before it (frame 0 with frame 7, since the walk
loops). When you walk, your whole body bobs up and down, and pxart first finds that bob:

- `shift +0,+1` means the whole hero moved 0 pixels sideways and 1 pixel down (+1 is
  down, because y grows down).
- `then 30px (8%; 4 past the edge)` is what still changed after taking that move out: 30
  pixels, 8% of the hero. That's the arms and legs, the part you actually drew. 4 of them
  are feet the move pushed past the bottom of the canvas: the feet stayed where they were,
  so they count, though no pink pixel can show them.
- `(no shift: 205px)` is how many pixels changed without taking the bob out. Most of
  those are just the bob.
- `(over drawn: 16px, contrast 60/255)` looks at the changed pixels that were drawn in
  both frames, where a leg swung over the hero itself rather than over the background: 16
  of them, and their brightness changed by 60 on average, from 0 (the same shade) to 255
  (black to white). A near leg crossing a far leg of almost the same shade reads 2 or 3,
  and that motion is hard to see even though pixels changed.

In [`walk.strip.png`](walk.strip.png), the top row is the frames and the bottom row
marks in pink exactly those leftover pixels:

![the walk strip: frames on top, what changed below](walk.strip.png)

If a walk frame shows `then 0px`, nothing moved but the bob: the legs are missing a pose.

The last line `anim` printed compares the walk's two strides:

```text
  steps: 4-7 against 0-3, mirrored: 27px differ (2%); worst 8px, 6 against 2
```

A walk seen from the front is two strides, one per leg, and the second should be the first
mirrored: frame 4 strikes frame 0's pose with the other leg. Here 27 pixels of the shapes
differ, 2%, and the worst pair is frame 6 against frame 2, with 8 of them. A limp, one
stride short or stiff, shows up as a much bigger number, even when every frame's own line
looks busy. A side view is compared as drawn instead of mirrored.


## Step 5: Play the idle

The idle is different: the legs stand still and only the body above them breathes.

```sh
pxart anim hero.px:idle/right -o idle.gif --scale 4
```

Two of its lines:

```text
  idle/right/0               400ms  vs idle/right/3: shift +0,+0 then 14px (2%) (over drawn: 8px, contrast 58/255)
  idle/right/1               240ms  vs idle/right/0: no shift then 237px (41%) (rows 34+ still; shift +0,+1: 52px, 4 past the edge) (over drawn: 194px, contrast 88/255)
```

Frame 0 shows its own 400 ms from Step 1. For frame 1, shifting the whole hero would
make the still legs look like they moved, so pxart doesn't shift. It says `no shift`,
and `rows 34+ still`: row 34 and every row below it are exactly the same as in the frame
before. That's how you know the feet are planted. The shift it would have used comes
last, for comparison.

![the idle strip](idle.strip.png)


## Step 6: Lay one frame over another

A 1-pixel move is easy to miss by eye. `onion` draws one frame over a red silhouette of
another, and says how the edges moved:

```sh
pxart onion hero.px:walk/down/0 hero.px:walk/down/1 -o onion.png
```

`hero.px:walk/down/0` names one frame: the group, a slash, and the frame's number. The
first frame is A (the silhouette), the second is B.

```text
A (frame walk/down/0) covers x 4..19, y 0..31 (on the 24x32 canvas, lined up by pivot)
B (frame walk/down/1) covers x 4..19, y 1..31
B vs A: left +0, right +0, top +1, bottom +0; best shift +0,+1 then 30px changed (4 past the edge) (no shift: 205px)
wrote onion.png
```

The *canvas* is the 24x32 area both frames are drawn on, placed so their pivots land on
the same pixel. The first two lines say which columns and rows each frame's drawn pixels
cover: A's go from row 0 to 31, B's from row 1 to 31. The third line compares them.

`top +1`: B's top edge is 1 pixel lower than A's, so the head dropped. `bottom +0`: the
feet stayed on the ground. The red peeking out above the head is where A was. On the
right, the pixels that still differ after the best shift are pink:

![frame 1 over frame 0's silhouette](onion.png)


## Step 7: Check just the feet

To see whether a foot lifted, look only at the bottom rows:

```sh
pxart onion hero.px:walk/down/0 hero.px:walk/down/3 --feet 6 -o onion-feet.png
```

`--feet 6` counts only the bottom 6 rows, so a swinging arm above doesn't get mixed in.
The image darkens the rows it isn't looking at.

```text
A (frame walk/down/0) covers x 7..16, y 26..31 (rows 26-31 of the 24x32 canvas, lined up by pivot)
B (frame walk/down/3) covers x 7..16, y 26..30
B vs A (bottom 6 canvas rows 26-31; A opaque in 26-31, B in 26-30): left +0, right +0, top +0, bottom -1; best shift +0,+0 then 11px changed (no shift: 11px)
wrote onion-feet.png
```

`bottom -1`: in frame 3 the lowest pixel is 1 row higher (it stops at row 30, not 31).
One foot is off the ground. `best shift +0,+0`: no move of the whole sprite lines the
feet up better, because only one foot rose. The right half of the image paints the 11
changed pixels pink, so you can see which foot it was.

![the feet of frame 3 over frame 0's](onion-feet.png)


## Try it yourself

- **Slow it down.** `pxart anim hero.px:walk/down --fps 4 -o slow.gif --scale 6` plays
  the walk at 4 frames a second, whatever the `ms` in the file say.
- **Just the numbers.** `pxart anim hero.px:idle/right`, with no `-o`, prints the lines
  and writes nothing.
- **The other foot.** `pxart onion hero.px:walk/down/4 hero.px:walk/down/7 --feet 6 -o
  feet47.png` should show the other foot lifting the same way.


## Commands used

- `pxart sheet FILE -o OUT.png`: every frame side by side. `pxart help sheet`
- `pxart anim FILE:GROUP -o OUT.gif`: a GIF, a strip and a line of numbers per frame.
  `pxart help anim`
- `pxart onion FILE:A FILE:B -o OUT.png [--feet N]`: one frame over another's silhouette.
  `pxart help onion`

The [Commands section](../../README.md#commands) of the main README covers all of them.
