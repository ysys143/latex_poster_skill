# latex-poster

A Claude Code skill for building large-format LaTeX conference posters that are
**derived from measured content** rather than hand-placed, and **verified against
the rendered raster** rather than against the source.

![example poster](docs/example.png)

## Why

At A0 the compiler stops helping. With absolute placement there is no overfull
box, no reflow, no warning. A poster can be 2cm too wide, carry a caption sitting
on top of a figure, and leave a 6cm hole in a card — and still compile perfectly,
report an exact page size, and look plausible in a thumbnail.

So this skill does two things:

- **Derives the layout.** Card heights come from TeX-measured text, band
  boundaries chain from card heights, and the page-wide gap is solved so the
  chain fills the page exactly. Three real constants survive: the page box, the
  margin, and a minimum gap. Everything else is computed.
- **Verifies against pixels.** Every gate reads the rasterised page and the
  build's own `cards.json`, so no checker holds a private copy of a number the
  build owns.

It comes out of a 26-hour port of a hand-laid PowerPoint poster into LaTeX —
26 rounds of feedback, and six recorded occasions where the confident diagnosis
turned out to be the wrong one. Those six are in
[`working-method.md`](skills/latex-poster/references/working-method.md).

## Install

Skills are directories. Drop it wherever your Claude Code config lives:

```bash
git clone https://github.com/ysys143/latex_poster_skill.git
cp -r latex_poster_skill/skills/latex-poster ~/.claude/skills/
```

If `CLAUDE_CONFIG_DIR` points elsewhere (`~/.claude-3`, say), install into that
directory's `skills/` instead. For one project only, use
`<project>/.claude/skills/`.

Then ask for a poster, or invoke it by name.

## Try the scaffold directly

The skill ships a working build, usable without Claude:

```bash
export PATH="/Library/TeX/texbin:$PATH"
cp -r skills/latex-poster/assets/scaffold my-poster && cd my-poster
./build.sh
```

Edit `spec.json` — content, type scale, palette, page box — and build again.
There are no coordinates in `spec.json`, by design. The first run deliberately
fails the image-dpi gate, because the shipped figure is a low-resolution
placeholder.

Requires a TeX installation with `lualatex`, plus `pdfinfo` / `pdffonts` /
`pdftoppm` / `pdfimages` (poppler). On a minimal distribution:

```bash
tlmgr --usermode install tikzposter xstring a0poster pgfopts environ \
      trimspaces adjustbox collectbox luatex85 enumitem
```

## What's in it

```
skills/latex-poster/
├── SKILL.md                       the method, the gates, the traps
├── references/
│   ├── layout-model.md            derivation chain, the solve, two-pass measurement
│   ├── verification.md            each gate and what it CANNOT catch
│   ├── class-traps.md             tikzposter / baposter / beamerposter silent failures
│   ├── typography.md              silent font substitution, lost spaces, hyphenation
│   ├── spec-sources.md            adjudicating a bundle whose file names lie
│   └── working-method.md          running the revision loop; six wrong calls
├── scripts/
│   ├── inspect_region.py          pixel measurement: bounds / rows / density / columns
│   ├── check_layout.py            card overflow, gap uniformity, fill
│   └── preflight.py               page box, embedding, Type 3, image dpi
└── assets/scaffold/               a working build: spec.json -> poster.pdf
```

The reference documents contain only things that cost something to learn. A
sample:

- `current page.north west` does not resolve inside tikzposter's master picture.
  No error — every coordinate falls back to the page centre and the whole poster
  lands shifted half a page.
- Estimating text height from character counts omits the last line's descender.
  That is 2–3pt at 26pt type, and it produced a real 0.08cm overlap on an A0
  print. The fix is a separate TeX measurement pass, not a bigger fudge factor.
- A card-fill threshold applied to a deliberately sparse card caused figure rows
  to be spread from a 2.0cm gap to 5.56cm. The metric improved; the poster got
  worse.

## Verification

Every claim in the scaffold was run on the machine it was written on. The
example build produces an exact A0 page box (2383.94 x 3370.39 pt), one page,
zero Type 3 fonts, four embedded faces and no unintended ones, uniform 1.20cm
gaps across all five card boundaries, and body ink inside the 2.5cm margin. The
three abort paths — content does not fit, header top margin too small, stale
measurement — were each triggered deliberately and confirmed to exit non-zero.

## Licence

MIT.
