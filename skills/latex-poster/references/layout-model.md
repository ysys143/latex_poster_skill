# Layout model

- [Derive everything](#derive-everything)
- [The solve](#the-solve)
- [Where the slack goes](#where-the-slack-goes)
- [Two-pass text measurement](#two-pass-text-measurement)
- [Sizing the header from the title](#sizing-the-header-from-the-title)
- [Fail loudly](#fail-loudly)

## Derive everything

Absolute placement tempts you to hardcode coordinates lifted from a reference
deck. Don't. Reference coordinates encode the *reference's* content, and the
moment your content differs by one line the whole page drifts.

```
measured text heights + fixed figure sizes
        |
        v
card heights          = content + designed padding
        |
        v
band boundaries       = chained from card heights
        |
        v
gap G                 = solved so the chain fills the page exactly
        |
        v
header band height    = solved from the title's measured width
```

Only three real constants survive: the page box, the margin, and `GAP_MIN`.

**A hardcoded value sitting alongside solved values will drift.** After the card
gaps became a solved value (2.72cm) while the body's top edge stayed a constant
copied from the reference deck, the header-to-body gap came out at 1.53cm —
*smaller* than the gap between sibling cards, inverting the visual hierarchy.
The reference deck had it the other way round (1.70 vs 1.40).

The general form: any spacing that stands alongside a solved spacing must either
be solved too, or expressed as a ratio of it. The scaffold uses
`header_gap_ratio`, so the header gap tracks the card gap by construction and
cannot invert.

## The solve

The vertical chain across the page:

```
header band -> header_gap_ratio * G -> band -> G -> band -> G -> band -> page bottom
```

and within a band, the tallest column decides the band's height:

```
band_height(G) = max over columns of ( sum(card heights) + (n_cards - 1) * G )
```

The reference implementation solved this by case analysis — assume the left
column is critical, solve the linear equation for G, then check whether the left
column really is taller at that G; repeat for the right; keep the consistent
solution. That works for two columns and does not generalise: the number of
cases grows with the number of columns, and every band multiplies it.

Use bisection instead. `required_height(G)` is continuous and monotonically
increasing in G, because every coefficient is non-negative and `max` preserves
monotonicity. So:

```python
lo, hi = gap_min, gap_min + 200
for _ in range(200):
    mid = (lo + hi) / 2
    lo, hi = (mid, hi) if required_height(mid) < avail else (lo, mid)
```

This is correct for any number of bands and columns, and it is shorter than the
case analysis it replaces.

## Where the slack goes

The short column in a band has leftover height. So, usually, does the page.
Two defensible destinations:

| | Effect |
|---|---|
| **into the gaps** | boxes stay tight to their content; air sits between them |
| **into the cards** | tight uniform rhythm; boxes are roomier than their content |

**This is a design decision, not a technical one**, and it is visible from
across the room. Do not bury it in a default — the scaffold exposes it as
`slack_to`. If you cannot ask, build both and look at them; the difference is
obvious in a thumbnail.

Two rules regardless of which you pick:

- Gaps stay uniform page-wide. A short column distributes its own leftover into
  its own cards, proportionally, so the slack lives where the fill gate can see
  it rather than accumulating as an irregular gap.
- Some elements must not stretch. A fixed-height callout banner is
  `flexible: false` and is excluded from proportional distribution; stretching
  it turns a deliberate accent into an accident.

## Two-pass text measurement

Estimating rendered text height in the generator does not work. The estimate

```python
n_lines = ceil(n_chars / chars_per_line)
height  = n_lines * leading
```

ignores that TeX breaks at word boundaries, and omits the final line's
descender — a systematic 2–3pt shortfall at 26pt type. That shortfall produced a
real overlap: body text ending at y=113.80cm against a figure starting at
113.72cm. 0.8mm, invisible on screen, and on an A0 print the descenders are
sliced off.

Tuning the fudge factor cannot fix it. Raising it flags layouts that actually
fit; lowering it misses real collisions. One knob, two failure directions — the
factor in question had already been lowered from 0.55 to 0.46 for exactly the
opposite complaint.

Measure instead. Text height depends only on (text, width, font, leading) and
not on position, so the measurement pass needs no layout at all:

```
gen --measure -> measure.tex -> engine -> measure.txt -> gen -> poster.tex -> engine x2
```

Details that are not optional:

- The measurement document must use the **same preamble** as the poster. Font
  metrics differ otherwise, and the difference is small enough to look fine.
- Height is `ht + dp`. The descender lives in `dp`; that is the whole point.
- Measure a bullet list as **one block**, not per item — `itemsep`/`topsep` are
  lost when summing parts.
- Key each entry by a hash of `(kind, text, width, role, alignment)`. Alignment
  matters: measuring a centred block as left-aligned gives a different line
  count. Use a separator that cannot occur in the text (`\x1f`), so that
  `("a b", "c")` and `("a", "b c")` cannot collide into one key.
- A missing key means the content changed. **Fail, with an instruction to re-run
  the measurement pass.** Never fall back to an estimate.

Delete the estimator once measurement lands. Left in the tree it becomes a
fallback, and the bug returns silently.

## Sizing the header from the title

The title is the one element that reaches the right margin, which makes it both
the strongest structural device on the page and the one thing that can break the
ink bound.

```
title_pt = ref_pt * measure_width / natural_width_at_ref_pt
```

A single line scales linearly, so its height scales by the same factor. Clamp it
so it cannot exceed the measure.

Growing the header band steals from the body, so `G` shrinks. There is a natural
stopping point — the band height at which the title exactly fills the measure.
Below it the title falls short of the margin; above it the title cannot grow and
only the card gaps suffer. Compute the trade-off table before choosing:

```
band 12.20   G 2.42   title 49.3cm
band 13.50   G 2.17   title 63.1cm
band 15.02   G 1.88   title 79.1cm   <- fills the measure; the stopping point
band 17.49   G 1.40   title 79.1cm   <- G at its floor, nothing gained
```

"How much bigger should the title be" stops being a matter of taste once the
table exists.

Internal header gaps should be fixed ratios and the residual should go to the
**top** margin, so the top margin is naturally the largest space in the band. If
it is smaller than the gaps below it, the title reads as pressed against the
page edge. The scaffold asserts this rather than documenting it.

## Fail loudly

When content does not fit, raise. Do not compress.

Every agent handed a fitting problem shaved padding and line spacing until it
fit, and the result was a cramped poster nobody chose. Whether to shrink a font,
cut a sentence, or grow the page is the author's call.

```python
assert slack >= 0, f"needs {req:.2f}cm, has {avail:.2f}cm — short {req-avail:.2f}cm"
```

The assert pays for itself. Making the constraint binding immediately exposed a
figure helper that added a 1.2cm caption reserve to figures **that had no
caption** — pure waste, invisible for as long as there was slack to absorb it.

And when it fires, the fix is often not what it looks like. A 0.07cm shortfall
was resolved by moving slack out of an over-tall card elsewhere on the page,
with no font or content change at all. That was only visible because the build
refused to guess.
