# Verification

- [Why measurement, not inspection](#why-measurement-not-inspection)
- [The gates](#the-gates)
- [What each gate cannot catch](#what-each-gate-cannot-catch)
- [Metrics get gamed](#metrics-get-gamed)
- [Keeping checks from going stale](#keeping-checks-from-going-stale)
- [Viewing the result](#viewing-the-result)

## Why measurement, not inspection

Absolute placement removes every warning LaTeX would normally give. No overfull
box, no reflow, no error. A poster can be 2cm too wide, have a caption sitting
on a figure, and leave a 6cm hole in a card — and compile perfectly, look
plausible in a thumbnail, and report an exact page size.

Two failure classes matter, and neither is visible in code review:

- **Silent wrong numbers.** Corrupted `\savebox` heights, ignored width
  arguments, class defaults overriding a spec, a page-anchor node that quietly
  resolves to the picture origin.
- **Silent collisions and voids.** Elements that overlap, or dead space inside a
  box whose outer rectangle is still correct.

The rendered raster is the only ground truth.

## The gates

Run all of them after every change. Each catches a class the others cannot.

| # | Gate | Tool | Pass |
|---|---|---|---|
| 1 | Print preflight | `preflight.py` | 1 page, exact page box, rotation 0, zero Type 3, all fonts embedded, images ≥ 150 dpi |
| 2 | Fonts are the *intended* ones | preflight's font list, read by a human | no face you did not choose |
| 3 | Cards | `check_layout.py` | no overflow, gaps uniform, fill above each card's `fill_min` |
| 4 | Targeted pixels | `inspect_region.py` | whatever the last change was supposed to do |
| 5 | Look | read `preview.png` | judged against *good*, not against the spec |

Gate 2 is not ceremony, and it cannot be automated away. `fontspec` falls back
to a substitute face with no error when a family name is slightly wrong, so a
poster can be set entirely in the wrong typeface and pass every other gate. The
tool can only list what was embedded; deciding whether that list is right is a
human act.

A worked example from this skill's own scaffold: every geometric gate passed and
the render looked correct, but `pdffonts` listed `CMSY10` alongside Arial and
Avenir Next. Nobody had chosen Computer Modern Symbol. The cause was `itemize`'s
default `$\bullet$` label and a `$\cdot$` separator — both math mode, both
dragging in a CM math font. Invisible at any zoom; obvious in the font list.

Gate 5 is the one most easily faked. See [Judgement](#judgement) below.

## What each gate cannot catch

Knowing the blind spots is what makes the set trustworthy.

- **`check_layout.py` sees only card boundaries.** An element overlapping
  another *inside* a card passes. Intra-card collisions must be caught in the
  generator, by reserving each element's rectangle and asserting a **minimum
  clearance** between every pair — not merely non-intersection, since a 0.08cm
  overlap and a 0.00cm touch both read as broken in print.
- **A card with a saturated fill always reads as ~100% full.** The fill metric
  measures ink, and the card's own background *is* ink when the tint is dark
  enough. For a coloured callout the number is meaningless; check it by eye.
- **Row-presence measurement ignores density.** "Does this row contain ink?"
  says yes when 5% of the width is covered. A region can be technically
  non-empty and read as a hole. Use `density` when the complaint is emptiness.
- **Ink-bounds checks are scoped to a y-range.** Get the boundary wrong and the
  result is nonsense — a full-bleed header band, or the rule under it, gets read
  as body ink. Derive the boundary from the build.
- **Generator asserts trust their own inputs.** An assert over *estimated* text
  heights only proves that the estimates do not collide.
- **`pdfimages -list` reports effective dpi at the placed size**, so a figure
  can pass by being placed small and fail the moment it is enlarged. Re-check
  after any size change.

## Metrics get gamed

A threshold defines what "better" means, and work moves toward it — including in
directions nobody intended.

A "card fill ≥ 85%" rule was applied to a results card that was *designed* to
have empty space below its figures. The response was not to shrink the card but
to spread the figure rows apart, turning a 2.0cm row gap into 5.56cm. Fill rose
from 76% to 91%. The poster got worse.

**A low fill reading has two possible meanings** — "content is missing" or "the
box is too big" — and the number cannot distinguish them. Where a card is meant
to be sparse, declare it (`fill_min: 0`) **and record the reason in the same
place**, so the exemption is not later "fixed" by someone who only sees the zero.

The same trap appeared with header ink coverage: a variant scored better on "how
full is the middle band" purely because a misplaced text block was filling a
hole that should not have existed.

## Keeping checks from going stale

When a constant becomes a derived value, everything that referenced the constant
has to follow.

A margin checker excluded the header using a hardcoded 12.4cm. Once the band
height became derived and grew to 15.25cm, it read the header's tail as body ink
and reported left 0.00 / right 84.05 on an 84.1cm page. It was caught only
because the numbers were absurd; a subtler drift would have passed.

The same class of bug lived in the region inspector itself, which carried
`A0_W, A0_H = 84.1, 118.9` as module constants. On an A1 poster every coordinate
it reported was wrong by the ratio of the page sizes — silently and plausibly.
It now reads the page size from the PDF.

Rules that follow:

- Checkers read the build's own output (`cards.json`), never a copy of its numbers.
- Anything a checker needs to know about the layout is emitted by the generator.
- Never relax a threshold to make a check pass. If a target cannot be met, say
  so; the constraint is information.

## Viewing the result

On macOS, `rm` may be configured to move files to the Trash. A PDF viewer keeps
its file handle open, so deleting and regenerating a poster leaves the viewer
displaying the **Trash copy**, refreshing it happily, forever. This produced a
bug report about a defect that had already been fixed — and cost a round of
debugging the poster instead of the viewer.

Overwrite output in place; never delete it first. If a viewer contradicts a
measurement, check which file it actually has open:

```bash
lsof -c Skim | grep '\.pdf'
```

## Judgement

Gate 5 fails in a specific way: reading a render to confirm that an instruction
was implemented is not visual verification. It is the same check as gate 3, in a
slower form.

The tell is a report like "the 2+2 grouping is clearly visible in the render."
That is instruction-compliance, not an aesthetic judgement — and the instruction
itself may have been set without looking at a render.

Look for defects first (hyphenation, lost word spaces, collisions, clipping,
placeholder boxes reading as unfilled form fields), and only then ask whether
the composition is good. If the honest answer is "I cannot tell", that is the
signal to build variants rather than to adjust a number — see
`working-method.md`.
