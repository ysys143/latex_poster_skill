---
name: latex-poster
description: "Build, verify and print-prepare a large-format LaTeX conference poster (A0/A1/36x48in, any size) using absolute placement, content-derived layout and two-pass TeX text measurement. Use when creating a poster from a paper, a slide deck or a spec bundle; when porting a hand-laid PowerPoint/Keynote poster into LaTeX; when a rendered poster looks wrong — overlapping text, clipped figures, uneven gaps, dead space, a header that reads unfinished — and the cause has to be located; when choosing between tikzposter, beamerposter and baposter; and when preparing a poster for a print shop (page box, embedded fonts, Type 3, image dpi, bleed, CMYK). Also use when a poster build silently produces wrong geometry despite compiling cleanly."
---

# Large-format LaTeX posters

A conference poster is not a scaled-up document. At A0 the compiler stops
helping: with absolute placement there is no overfull box, no reflow, no
warning. A poster can be 2cm too wide, carry a caption sitting on top of a
figure, leave a 6cm hole in a card — and compile perfectly, report an exact page
size, and look plausible in a thumbnail.

So the method here is: **derive the layout from measured content, and verify
against the rendered raster.** Not against the source, and not against the spec.

`assets/scaffold/` is a working implementation of that method. Copy it and
adapt it; do not start from a blank `.tex`.

## Start here

```bash
cp -r <skill>/assets/scaffold my-poster && cd my-poster
export PATH="/Library/TeX/texbin:$PATH"      # BasicTeX is not on PATH by default
./build.sh                                    # measure -> generate -> typeset x2
```

Then edit `spec.json` — content, type scale, palette, page box — and run
`./build.sh` again. There are no coordinates in `spec.json`, by design.

The pipeline must run whole and in order:

```
gen_poster.py --measure -> measure.tex -> engine -> measure.txt
                        -> gen_poster.py -> poster.tex + cards.json -> engine x2
```

A stale `measure.txt` is worse than a missing one: it positions text using
heights that belong to older wording. The generator aborts on a missing key
instead of estimating, which is what makes running the pipeline in order safe.

`sudo` is usually unavailable for TeX installs. Use
`tlmgr --usermode install <pkg>` (lands in `~/Library/texmf` on macOS).

## The model

Read `references/layout-model.md` before changing how anything is positioned.
The dependency chain:

```
measured text heights + fixed figure sizes
  -> card heights      = content + designed padding
  -> band boundaries   = chained from card heights
  -> gap G             = solved so the chain fills the page exactly
  -> header band       = solved from the title's measured width
```

Three real constants survive: the page box, the margin, and `GAP_MIN`.
Everything else is computed.

**A hardcoded value sitting alongside solved values will drift.** This is the
single most productive rule in the whole skill — it has explained three separate
defects, each of which looked like an unrelated spacing bug.

Where leftover height goes — into the gaps, or into the cards — is a *design*
decision, visible from across the room. The scaffold exposes it as
`slack_to: "gaps" | "cards"` rather than burying a default. Ask, or show both.

## Making a change

1. **Find the authority.** Wording, colours, figure rectangles and geometry each
   have exactly one source of truth, and file names are not reliable guides to
   which. `references/spec-sources.md`.
2. **Change the derivation, not a coordinate.** If you are about to type a
   number that positions something, stop and ask what it should be derived from.
3. **Build.** If it aborts because content does not fit, report the shortfall in
   cm and stop. Do not shave padding, leading or font size to make it fit —
   that is the author's decision, and every agent that has made it silently
   produced a cramped poster nobody chose.
4. **Run every gate below.** All of them, after every change.
5. **Look at the render and judge it as a design**, not as a spec checklist.

## Verification gates

Full rationale and, more importantly, each gate's blind spot:
`references/verification.md`.

| Gate | Command | Pass |
|---|---|---|
| Print preflight | `scripts/preflight.py poster.pdf --expect 84.1x118.9` | 1 page, exact page box, zero Type 3, all embedded, images ≥ 150 dpi |
| Fonts are the *intended* ones | read preflight's font list | no face you did not choose |
| Cards | `scripts/check_layout.py poster.pdf cards.json` | no overflow, gaps uniform, fill above each card's `fill_min` |
| Targeted pixels | `scripts/inspect_region.py` | whatever this change was meant to do |
| Visual | read `preview.png` | judged against *good*, not against the spec |

`check_layout.py` reads `cards.json`, which the generator emits, so it cannot go
stale against the layout. Never hardcode a rectangle into a checker, and never
relax a threshold to make a check pass — if a target cannot be met, that is
information.

## Measuring the render

`scripts/inspect_region.py` reads the rasterised page, which is the only ground
truth for absolute placement. Coordinates are cm from the page's top-left, and
the page size is read from the PDF rather than assumed.

```bash
S=<skill>/scripts/inspect_region.py
python3 $S poster.pdf bounds  --y 20.6 118.9              # margins respected?
python3 $S poster.pdf rows    --rect 2.5 70 81.6 100      # collisions and voids
python3 $S poster.pdf density --rect 2.5 70 81.6 100      # is it really empty?
python3 $S poster.pdf columns --y 0 20.6 --edges 2.5,20,40,55,66,81.6
```

Pick deliberately: `rows` answers "do these two things collide"; `density`
answers "does this read as empty" — a row can carry ink across 5% of its width
and still be a hole. Background tints are not ink; the default threshold already
excludes them.

Any y-boundary a gate needs must come from `cards.json` (`body_top_cm`), never
from a remembered number. A checker that kept its own copy of the header height
read the header's tail as body ink the moment the band became derived.

## Traps

`references/class-traps.md` — read before writing placement code. These are all
silent failures; every one cost a round to diagnose.

- `\block[x=,y=]` does not exist in tikzposter. Absolute placement is a bare `\node`.
- `current page.north west` does not resolve inside tikzposter's master picture.
  It falls back to the picture origin — the page centre — with no error, and the
  whole poster lands shifted half a page. Convert to centre-origin coordinates.
- Never open `\begin{tikzpicture}` in the body; the document is already inside one.
- `\savebox` inside that scope returns garbage heights, and compiles cleanly.
- `\the\y1` is a syntax error in a pgf `let`; the bindings are macros, not registers.
- tikzposter already loads `geometry`, so `\usepackage[...]{geometry}` is an
  option clash. Use `\geometry{...}` to set a non-A0 page.
- Omitting `margin`/`innermargin`/`colspace` silently applies 1.5cm margins.
- Every node needs `inner sep=0pt`.

`references/typography.md` — fonts substitute silently, word spaces vanish after
colour and font switches, and `\hyphenpenalty` alone does not stop hyphenation.

## Judgement

Two failure modes recur, and no gate catches either.

**Confirming the spec is not visual verification.** Reading a render to check
that an instruction was implemented is the same check as the geometric gates, in
a slower form. Look for defects first — hyphenation, lost word spaces,
collisions, clipping — then ask whether the result is *good*.

**Thresholds get satisfied in unintended ways.** A "fill ≥ 85%" rule applied to
a deliberately sparse card produced figure rows spread from a 2.0cm gap to
5.56cm: the metric improved and the poster got worse. A low fill can mean
"content missing" *or* "box too big", and the number cannot tell them apart.
Where a metric and the design disagree, question the metric.

When a layout question is genuinely a matter of taste, do not tune numbers in
the dark. Build two or three variants, render them, and compare — and include
one that could refute your own diagnosis. `references/working-method.md` covers
how to run that loop, and records six occasions on which the confident
diagnosis was the wrong one.
