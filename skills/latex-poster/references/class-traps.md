# Poster class landmines

Every item was hit in practice and cost a round to diagnose. Symptoms come
first, because these failures are mostly silent.

- [Choosing a class](#choosing-a-class)
- [tikzposter: absolute placement](#tikzposter-absolute-placement)
- [tikzposter: the page anchor does not resolve](#tikzposter-the-page-anchor-does-not-resolve)
- [tikzposter: never open a tikzpicture](#tikzposter-never-open-a-tikzpicture)
- [tikzposter: savebox returns garbage](#tikzposter-savebox-returns-garbage)
- [tikzposter: pgf let bindings are not registers](#tikzposter-pgf-let-bindings-are-not-registers)
- [tikzposter: class options silently change the page](#tikzposter-class-options-silently-change-the-page)
- [tikzposter: a non-A0 page size](#tikzposter-a-non-a0-page-size)
- [tikzposter: block titles and inner sep](#tikzposter-block-titles-and-inner-sep)
- [baposter](#baposter)
- [beamerposter](#beamerposter)
- [Required packages](#required-packages)

## Choosing a class

| | Absolute placement | Notes |
|---|---|---|
| **tikzposter** | yes, via bare `\node` | The workable choice for a derived layout. Everything below is the cost of that choice. |
| **baposter** | no | Boxes are positioned only by `column=` / `below=` / `span=` relations. A 70:30 footer needs a `columns=10` micro-grid plus `span=7`/`span=3`. Not on CTAN — it has to be vendored. Emits Type 3 fonts by default. |
| **beamerposter** | no | Column heights are not balanced automatically; band balance has to be hand-tuned with `\vspace`/`\vfill`, which is precisely the hand-tuning a derived layout exists to remove. |

If the poster reproduces a hand-laid deck with exact figure rectangles,
tikzposter with bare nodes is the only one of the three that can express it.

## tikzposter: absolute placement

`\block[x=…, y=…]` **does not exist.** The `block` key list is exactly:

```
bodyinnersep bodyoffsetx bodyoffsety bodyverticalshift bodywidthscale
linewidth roundedcorners titlecenter titleinnersep titleleft
titleoffsetx titleoffsety titleright titlewidthscale
```

Published examples showing `\block[x=10, y=50]` are wrong. Verify:

```bash
grep -o 'define@\(bool\)\?key{block}{[a-z]*}' "$(kpsewhich tikzposter.cls)"
```

Absolute placement works through a **bare `\node`**. tikzposter's body is already
inside a master `tikzpicture`, so a node in the document body is legal.

## tikzposter: the page anchor does not resolve

This one is the most expensive, because the failure is total and silent.

```latex
% WRONG inside tikzposter
\node[anchor=north west] at ([shift={(2.5cm,-2.5cm)}]current page.north west) {...};
```

`current page` only resolves when the enclosing picture carries
`remember picture`, and tikzposter's master picture does not. There is **no
error and no warning**. Every coordinate falls back to the picture origin, which
is the page centre, so the entire poster lands shifted half a page right and
half a page up, with the header off-canvas. It compiles, reports the correct
page size, and passes a font check.

tikzposter's origin is the page centre with y growing upward. Convert:

```
cx = x_cm - PAGE_W/2
cy = PAGE_H/2 - y_cm
```

```latex
\node[anchor=north west, inner sep=0pt] at (cx,cy) {...};
```

Adding `remember picture, overlay` to work around this is not an option here —
see the next entry.

## tikzposter: never open a tikzpicture

Opening `\begin{tikzpicture}` in the document body and using a custom
`\fontsize` inside it triggers unbounded recursion in pgf's font scope:

```
! TeX capacity exceeded, sorry [input stack size=10000].
\pgf@selectfontorig -> \pgf@selectfontorig
```

It reproduces on pdflatex, lualatex and xelatex — a pgf/tikzposter interaction,
not a font problem. `remember picture, overlay` pictures fail the same way, and
sometimes worse: the picture compiles but every subsequent `\maketitle`/`\block`
silently vanishes while `pdfinfo` still reports one page.

**Rule: no `\begin{tikzpicture}` anywhere in the body.** A bare `\node` does
everything needed, including full-bleed rectangles and custom `\fontsize`.

## tikzposter: savebox returns garbage

Because the body sits inside that master picture, `\savebox`/`\sbox`
measurement is corrupted there — a 24pt line measures as 6.22pt. It compiles
cleanly, so the wrong number propagates into the layout. That is worse than a
crash.

Measure with pgf's own coordinates:

```latex
\node[inner sep=0pt, text width=Wcm, align=left] (m) at (0,0) {...};
\path let \p1=(m.north), \p2=(m.south) in
  \pgfextra{\immediate\write\measout{KEY \y1\space\y2}};
```

Measuring in a plain `article` instead does **not** work either: a `\parbox`
does not carry the strut pgf adds for anchor alignment, so the height comes out
short and elements overlap by a few millimetres.

## tikzposter: pgf let bindings are not registers

```latex
\pgfextra{\immediate\write\out{KEY \the\y1}}   % ! You can't use `the character 1' after \the
```

In a `\path let`, `\x1`/`\y1` are macros that already expand to a dimension
string. Write `\y1`, not `\the\y1`.

## tikzposter: class options silently change the page

`\documentclass[a0paper,portrait]{tikzposter}` applies these defaults
(`\ExecuteOptionsX` in `tikzposter.cls`):

```
25pt, a0paper, portrait, margin=0mm, innermargin=15mm,
colspace=15mm, subcolspace=8mm, blockverticalspace=15mm
```

`innermargin=15mm` is a **1.5cm** page margin. A spec calling for 2.5cm
therefore renders 2cm too wide, centred, bleeding 1cm past each margin, with no
warning. Always pass the geometry explicitly.

Column widths come from the class, not from any width argument:

```
colwidth = fraction * visibletextwidth + fraction * colspace - colspace - linewidth
visibletextwidth = textwidth - 2 * innermargin
```

A width computed in a generator and passed to `\block` is **ignored**. Either
drive the class options, or place absolutely and do not use `\block` at all.

## tikzposter: a non-A0 page size

tikzposter loads `geometry` itself, so this fails:

```latex
\usepackage[paperwidth=59.4cm,paperheight=84.1cm]{geometry}
% ! LaTeX Error: Option clash for package geometry.
```

Use the command form, after `\documentclass`:

```latex
\geometry{paperwidth=59.4cm,paperheight=84.1cm,margin=0pt}
```

Verified to produce an exact page box (`pdfinfo` reports 1683.78 x 2383.94 pt
for A1) with fontspec and absolute placement both working.

## tikzposter: block titles and inner sep

`titleleft` sets `\raggedright` **inside** the title node; it does not move the
node. Node position comes from `titlewidthscale` (a fraction of block width,
centred) plus `titleoffsetx`. There is no shrink-to-fit for block titles — a
title chip narrower than its block needs a bare `\node`, which auto-sizes to its
text exactly.

pgf's default `inner sep` is ~0.3333em of the surrounding font — about 0.28cm at
poster sizes — applied on all four sides. Omitting `inner sep=0pt` on a
positioned node pushes the rendered text below its intended anchor. A
measurement pass that *does* set it will still report the correct height, so the
assert passes and only the rendered gap degrades. **Set `inner sep=0pt` on every
node.**

Finally, tikzposter stamps a "LaTeX TikZposter" watermark into the bottom-right
corner. Remove it with `\tikzposterlatexaffectionproofoff`.

## baposter

Not on CTAN; it has to be vendored into `~/Library/texmf/tex/latex/baposter/`
(record where the copy came from — a `PROVENANCE.txt` beside it).

**It emits Type 3 bitmap fonts by default**, which blur badly at A0 and are
rejected by print shops. Add `\usepackage{lmodern}` + `\usepackage[T1]{fontenc}`,
or use fontspec with a real system face, and confirm with `pdffonts`.

Box placement is relational only (`column=`, `below=`, `span=`); absolute
coordinates are not accepted.

## beamerposter

```latex
\documentclass[final]{beamer}
\usepackage[size=a0,orientation=portrait]{beamerposter}
```

Column heights are not balanced automatically, so band balance has to be
hand-tuned with `\vspace`/`\vfill`. That is exactly the hand-tuning a derived
layout exists to eliminate, so it is a poor fit for this method — though a fine
choice for a poster laid out by hand in the first place.

## Required packages

Minimal TeX distributions lack these, and tikzposter fails without them:

```bash
tlmgr --usermode install tikzposter xstring a0poster pgfopts environ \
      trimspaces adjustbox collectbox luatex85 enumitem
```

`a0poster` supplies `a0size.sty`, which tikzposter `\input`s directly — the
dependency is not declared anywhere. `luatex85` is needed for lualatex.
