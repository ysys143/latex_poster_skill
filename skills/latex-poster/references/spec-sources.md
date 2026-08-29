# Where the specification actually lives

A poster is usually ported from a bundle someone else assembled: a deck, a
figures folder, a content file, a style note. Those sources disagree, and the
file names are not reliable guides to which one is current.

- [Build an authority map first](#build-an-authority-map-first)
- [How to adjudicate a conflict](#how-to-adjudicate-a-conflict)
- [Reading geometry out of a pptx](#reading-geometry-out-of-a-pptx)
- [Figures](#figures)
- [Print requirements](#print-requirements)

## Build an authority map first

Write down, before touching anything, which single source owns each question.
One row per question, no ties:

| Question | Source |
|---|---|
| Page size, margins, type scale, card padding | the style/geometry note |
| Colours, and what each one means | the palette file |
| Wording | the content file |
| Figure rectangles and which file fills each | the slot/layout file |
| Figure images | the figures folder, named by the slot |
| Everything visual, when sources conflict | the author's own deck |

Then record where it disagreed. That list is worth more than the map.

## How to adjudicate a conflict

**Do not decide by which file sounds authoritative.** From a real bundle:

- A file named `..._vB_preview.pdf` — the most official-sounding artefact
  present, and the one the brief nominated as the reproduction target — was a
  **stale render**. It had the right column ordered `3 Predictions → 4 Paradigm`
  where the author's deck had `3 Paradigm → 4 Predictions`, and different
  section titles.
- A file named `slots_vB.json` was **not** the vB build's layout. It matched the
  author's deck.

The way that got settled was measurement, not argument. 14 of the 16 slots
agreed with the author's deck on image dimensions *and* x-coordinate, and y
differed by exactly 1.2cm in every case — the height of the figure's title strip
(`TITLE_H 1.05 + TITLE_GAP 0.15`), which the slot rectangle includes and the
image does not:

```
image_y = slot_y_cm + 1.2
```

**Error that is constant rather than scattered is evidence of a shared build
rule.** That is the signal to look for: a fixed offset means same origin,
different convention; scattered offsets mean different documents.

Two more failure shapes from the same bundle, both worth checking for:

- **A file can be current on one axis and stale on another.** The content file
  had the newest wording *and* out-of-date figure bookkeeping — it listed two
  figures as retired that the author's deck still showed. Take wording from it,
  take composition from the deck. A brief that says "wording comes from X" and
  "the deck is the target" has to say what happens when they disagree.
- **A slot can be structurally unable to express what it names.** A single
  8.9x6.8cm `logo` slot cannot represent three separate logos at their own
  coordinates. Don't drive three things from one rectangle.

Those two figures nearly went missing. A missing figure is not like a typesetting
defect: **it is invisible, because what is absent leaves no mark.** They were
caught only because several people parsed the author's deck independently and
reached the same conclusion. If one person is doing this, parse the deck rather
than trusting the content file's bookkeeping.

## Reading geometry out of a pptx

You rarely need `python-pptx` or LibreOffice. A .pptx is a zip and the slide is
XML:

```python
import zipfile
from xml.etree import ElementTree as ET

ns = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
EMU_PER_CM = 914400 / 2.54          # 914400 EMU = 1 inch = 2.54 cm

z = zipfile.ZipFile("poster.pptx")
root = ET.fromstring(z.read("ppt/slides/slide1.xml"))
for sp in root.iter():
    if sp.tag.split('}')[-1] not in ('sp', 'pic'):
        continue
    xfrm = sp.find('.//a:xfrm', ns)
    if xfrm is None:
        continue
    off, ext = xfrm.find('a:off', ns), xfrm.find('a:ext', ns)
    x, y = int(off.get('x')) / EMU_PER_CM, int(off.get('y')) / EMU_PER_CM
    w, h = int(ext.get('cx')) / EMU_PER_CM, int(ext.get('cy')) / EMU_PER_CM
    text = "".join(t.text or "" for t in sp.iter('{%s}t' % ns['a']))
```

Get the unit conversion wrong and the numbers look plausible but are nonsense.
**Check a known quantity first** — the page size should come out as the paper
size you expect — before trusting any extraction.

Filter card rectangles by width (a column width, a full-measure width, the
footer's two widths); inner text boxes otherwise pollute the list.

## Figures

- **Never resample.** Place each image at its stated size. The reason the
  original pipeline `assert`s its render size is so that a size mismatch fails
  loudly instead of shipping a rescaled bitmap.
- **Prefer PNG over SVG** unless `inkscape` is installed — LaTeX cannot place an
  SVG without it. A figures folder containing both is not offering a choice.
- Reserve caption space **only where there is a caption**. A blanket caption
  reserve wastes the same amount on every figure and stays invisible until the
  fit constraint becomes binding.

## Print requirements

| Check | Requirement |
|---|---|
| Page | exact target size in pt, one page, rotation 0 |
| Fonts | all embedded, zero Type 3, and the faces you intended |
| Images | ≥ 150 dpi at placed size; 300 is a comfortable target |
| Colour | the file is RGB — confirm whether the shop converts to CMYK or wants a converted file |
| Bleed | a full-bleed band puts ink at the page edge, so a 1mm trim error shows a white sliver. Ask whether bleed is required and at what size |
| Placeholders | every placeholder replaced, or explicitly accepted |

Saturated accents (a gold `#E1A22E`, a strong blue/red pair used on data marks)
can dull noticeably in CMYK. If those colours carry meaning, request a proof.

The one check nobody can do for you: **print a section at 100% on A4 and read
the axis labels and captions on paper.** Screen contrast at reduced scale does
not predict paper.
