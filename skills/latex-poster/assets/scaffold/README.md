# Scaffold

A working absolute-placement poster build. Copy the directory, edit `spec.json`,
run `./build.sh`.

```bash
export PATH="/Library/TeX/texbin:$PATH"
./build.sh
```

Out of the box it produces an A0 portrait poster with a full-bleed header band,
a two-column band, a full-width results band, and a 70:30 footer.

**The first run deliberately fails one gate.** `figures/placeholder.png` is a
low-resolution stand-in, so `preflight.py` reports it as under 150 dpi. That is
the dpi gate working; it clears when real figures replace the placeholder.

## Files

| File | Role |
|---|---|
| `spec.json` | all content and style. No coordinates. |
| `gen_poster.py` | measurement pass and layout pass |
| `build.sh` | runs the four stages in order |
| `figures/` | images, placed at their stated size and never resampled |

Generated, not edited: `measure.tex`, `measure.txt`, `poster.tex`, `poster.pdf`,
`preview.png`, `cards.json`.

`cards.json` is the build's own description of what it laid out. The gates in
`../../scripts/` read it, so they cannot go stale against the layout.

## spec.json

### page

```json
"page": {
  "w_cm": 84.1, "h_cm": 118.9, "margin_cm": 2.5, "gutter_cm": 1.6,
  "card_pad_x_cm": 1.2, "card_pad_top_cm": 1.0, "card_pad_bottom_cm": 0.8,
  "element_gap_cm": 0.7, "card_title_gap_cm": 0.6, "caption_gap_cm": 0.35
}
```

Any page size works — the class page box is set with `\geometry{}`. Common
alternatives: A1 `59.4 x 84.1`, A2 `42.0 x 59.4`, US `91.44 x 121.92` (36x48in).

### fonts, palette, type

```json
"fonts":   { "main": "Arial", "display": "Avenir Next" },
"palette": { "ink": "1A1A1A", "card": "FDFBF6", "accent": "E1A22E" },
"type":    { "title": 132, "section": 48, "body": 30, "caption": 24 },
"leading_ratio": 1.18
```

Font names are system family names resolved by `fontspec`, so **a typo produces
a silent substitution, not an error**. Check the font list that `preflight.py`
prints. Palette keys become colour names usable anywhere in the content.

Every key in `type` is a *role*. Elements select one with `"role": "body"`, and
adding a role is just adding a key. Nothing may go below 18pt.

### the solve

```json
"gap_min_cm": 1.2,
"header_gap_ratio": 1.2,
"slack_to": "cards"
```

`header_gap_ratio` expresses the header-to-body gap as a multiple of the card
gap, so the two cannot invert when the gap becomes a solved value. Keep it above
1.0 — the header gap should be the larger of the two.

`slack_to` decides where leftover page height goes:

- `"gaps"` — grow the page-wide gap. Boxes stay tight to their content.
- `"cards"` — hold the gap at `gap_min_cm` and grow the flexible cards.

Both are defensible and the difference is obvious in a thumbnail. Build both
before deciding.

### header

```json
"header": {
  "title": "{\\rmfamily The Fate of }{\\bfseries Uncertainty}",
  "title_max_pt": 240,
  "subtitle": "...", "byline": "...", "affiliation": "...",
  "top_margin_cm": 2.8,
  "gaps_as_title_fraction": [0.20, 0.34, 0.12],
  "band_fill": "cream", "rule_color": "accent",
  "rule_h_cm": 0.18, "rule_gap_cm": 0.7
}
```

The title is scaled so it fills the measure exactly, and the band height follows
from it. The three gaps are fractions of the title's height — set the *largest*
at the real semantic boundary (title+subtitle | byline+affiliation), or the four
lines read as four unrelated items.

The build asserts that `top_margin_cm` is at least as large as the biggest
internal gap. If it is not, the title reads as pressed against the page edge.

Note the two-group title: `{\rmfamily The Fate of }{\bfseries Uncertainty}`.
The trailing space lives **inside** the first group. Move it outside and TeX
eats it, giving "The Fate ofUncertainty" — with no warning.

### bands, columns, cards

```json
"bands": [
  { "widths": [7, 3],
    "columns": [ { "cards": [ ... ] }, { "cards": [ ... ] } ] }
]
```

`widths` is optional and gives relative column shares; omit it for equal
columns. Cards stack down a column, separated by the solved gap.

```json
{
  "id": "results",
  "title": "5 Results",
  "fill_min": 0.0,
  "fill_min_reason": "Designed sparse — do not 'fix' by spreading the figures.",
  "flexible": true,
  "fill": "card",
  "radius_cm": 0.0,
  "elements": [ ... ]
}
```

- `id` must be unique; it names the card in `cards.json` and in gate output.
- `fill_min` is the vertical fill the card gate expects. Lower it for a card
  that is *meant* to be sparse, and **always write `fill_min_reason`** — a bare
  `0` reads as an oversight and gets "fixed" later.
- `flexible: false` keeps a fixed-height callout out of the slack distribution.

### elements

```json
{ "type": "text",    "text": "...", "role": "body", "align": "left", "color": "ink" }
{ "type": "bullets", "items": ["...", "..."], "role": "body" }
{ "type": "figure",  "file": "figures/f1.png", "w_cm": 36.3, "h_cm": 13.0,
                     "caption": "{\\bfseries Fig 1.} ...", "offset_x_cm": 0 }
```

Figures are placed at exactly `w_cm x h_cm` and never resampled. Caption space is
reserved only when there is a caption.

### Strings are LaTeX source

Every string is passed to TeX as written. Inline markup works —
`{\bfseries ...}`, `{\itshape ...}`, `{\color{accent} ...}`, `--`, `\quad` — and
a literal `% & # _ $` must be escaped.

That is a deliberate trade: posters need inline emphasis and colour far more
often than they need a bare percent sign. It also means a stray `%` silently
comments out the rest of a line, so read the render.

Avoid math mode for punctuation. `$\cdot$` and `itemize`'s default `$\bullet$`
pull a Computer Modern math font into a poster set in Arial — nothing looks
wrong, and `pdffonts` shows `CMSY10`. Use `\textperiodcentered`, and the
generator already sets `label=\textbullet`.

## When the build refuses

```
CONTENT DOES NOT FIT.
  needs 121.30cm at the minimum gap 1.20cm
  page has 116.40cm
  short by 4.90cm
```

This is the design working. The build will not shave padding or leading to
absorb the overflow, because whether to cut a sentence, drop a font size or grow
the page is an author's decision. Fix it in `spec.json` and run again.

## Gates

```bash
S=../../scripts
python3 $S/preflight.py    poster.pdf --expect 84.1x118.9
python3 $S/check_layout.py poster.pdf cards.json
python3 $S/inspect_region.py poster.pdf rows --rect 2.5 70 81.6 100
```

Then read `preview.png` — and read it looking for defects, not looking for
confirmation that the spec was followed.
