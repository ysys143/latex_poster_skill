# Typography

- [Fonts silently substitute](#fonts-silently-substitute)
- [Faces you did not choose](#faces-you-did-not-choose)
- [Lost word spaces](#lost-word-spaces)
- [Hyphenation](#hyphenation)
- [Type 3 fonts](#type-3-fonts)
- [Sizing a display title](#sizing-a-display-title)
- [Judging a header](#judging-a-header)
- [Minimum sizes](#minimum-sizes)

## Fonts silently substitute

`fontspec` emits no error when a family name is slightly wrong — it falls back.
The poster compiles, passes every geometric check, and is set in the wrong face.

```bash
pdffonts poster.pdf
```

Confirm the intended display face **and** that body and figure text are still
the face the spec requires. Mixing is normal and correct: a display face for the
header, the spec's face for cards and figure interiors.

Verified working on macOS via `lualatex` + `fontspec` (`Helvetica Neue` needs
`UprightFont={* Condensed Bold}` for the condensed cut):

```
Arial   Avenir Next   Helvetica Neue Condensed Bold   Iowan Old Style Bold   Didot Bold
```

Test a candidate in a two-line `standalone` document before wiring it in.

## Faces you did not choose

A subtler version of the same problem: the poster is set in the right faces
*and* embeds one nobody asked for.

```
ArialMT   AvenirNext-Bold   Arial-BoldMT   Arial-ItalicMT   CMSY10   <- where did that come from
```

`CMSY10` is Computer Modern Symbol, and it arrives through **math mode**. The
two usual doors:

- `itemize`'s default label is `$\bullet$`. Set `label=\textbullet` (enumitem)
  so the marker is set in the text font.
- Separators typed as maths: `$\cdot$`, `$\times$`, `$-$`. Use
  `\textperiodcentered`, `\texttimes`, `--`.

Nothing about the render looks wrong, and every geometric gate passes. Only the
font list shows it.

## Lost word spaces

The most persistent regression of this kind. Switching colour or font mid-line
eats the following space, because TeX discards spaces after a control word:

```
in the Transformation from Absoluteto RelativeMagnitude
The Fate ofUncertainty
```

It recurred in **every** newly written header, at every size. Wrap each segment
in its own group and put the space inside it:

```latex
{\color{accent}Absolute} to {\color{rel}Relative} Magnitude
{\rmfamily The Fate of }{\bfseries Uncertainty}
```

There is no shared guard against this, so **check the rendered words every time
header code is written or rewritten.** A crop at 120dpi or higher shows it
immediately.

## Hyphenation

`\hyphenpenalty=10000\exhyphenpenalty=10000` is not sufficient — TeX still
hyphenates when it has no other option, which is exactly the narrow-column case
where it hurts (`Distributional hypothe-sis`, `shift pre-dicted`).

Disable it at the font level, **after** the font is selected:

```latex
{\fontsize{40}{47}\selectfont\bfseries\hyphenchar\font=-1 ...}
```

Order matters: a font switch after `\hyphenchar` resets it silently.

## Type 3 fonts

Type 3 fonts are bitmaps. At A0 they print with visibly ragged edges and print
shops reject them. `baposter` in particular emits them by default.

```bash
pdffonts poster.pdf | grep -c 'Type 3'   # must be 0
```

Fix with `\usepackage{lmodern}` + `\usepackage[T1]{fontenc}`, or by using
`fontspec` with a real system face.

## Sizing a display title

To make a title fill the measure, measure its width at a reference size and
scale:

```
title_pt = ref_pt * target_width / measured_width_at_ref_pt
```

**A condensed face is the wrong choice when height is the constraint.**
Condensed means narrower at the same cap height, so under a height budget it
delivers *less* width, not more. Measured on the same text at the same height
budget:

```
Helvetica Neue Condensed Bold   146.98pt -> 47.70cm
Avenir Next                     125.07pt -> 46.86cm
Iowan Old Style Bold            130.27pt -> 52.37cm   (widest)
```

Condensed helps when width is fixed and you need more characters per line — the
opposite problem. If the title cannot reach the measure, the constraint is the
band height, not the face: compute the trade-off table in `layout-model.md`
rather than switching fonts.

## Judging a header

Things that read as wrong, and what they actually mean:

- **Uniform gaps between four stacked lines** make them read as four unrelated
  items. Group them 2+2 (title+subtitle, authors+affiliation) with a clearly
  larger gap at the real boundary.
- **The top margin being smaller than the gaps below it** makes the title look
  pressed against the edge. Fix the internal gaps as ratios and send the
  residual height to the top margin, so it is naturally the largest.
- **Text ending well short of the right margin with an isolated element out
  there** reads as a hole. Either something must reach the right margin — a
  full-measure title does this and fixes it structurally — or the region must be
  defined as a row so the space reads as rhythm. On one poster this single
  change took the dead 55–66cm band from 0.6% to 14.0% ink coverage.
- **A subtitle wider than the title** inverts the silhouette and destabilises
  the block. Enlarging a subtitle to "even out" a size ratio causes exactly
  this: an even progression of ratios is a property of the numbers, not evidence
  of looking better.
- **Placeholder boxes with an outline and a label** read as unfilled form
  fields, not as reserved space. Use a filled tint with no border.
- **The closing rule sitting outside the band** rather than occupying its last
  few millimetres leaves the header looking unterminated. This one is worth
  measuring: a rule at 12.19–12.37cm under a band that ends at 12.20cm is a bug,
  and it reads as a vague "the header doesn't close" impression.

## Minimum sizes

Nothing on a large-format poster should be under **18pt** — that is the practical
floor for print legibility, not a style preference. A workable A0 scale:

```
title 132+   subtitle 54   byline 36   affiliation 24
section 48   callout 40    body 30     caption 24    references 20
```

Type set below the floor is usually a symptom, not a choice: it means content
did not fit and something silently compressed to make room. Fix the fit, not the
size.
