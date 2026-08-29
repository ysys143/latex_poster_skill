#!/usr/bin/env python3
"""Generate an absolute-placement LaTeX poster from spec.json.

Two modes, run in this order by build.sh:

    gen_poster.py --measure   ->  measure.tex   (nothing is laid out yet)
    gen_poster.py             ->  poster.tex + cards.json

The split exists because rendered text height cannot be estimated. Height
depends only on (text, width, font, leading) and not on position, so it can be
measured by a pass that does no layout at all. See references/layout-model.md.

Nothing here is a coordinate copied from a reference deck. Card heights come
from measured content, band boundaries chain from card heights, and the gap G
is solved so the chain fills the page exactly. The only true constants are the
page box, the margin and GAP_MIN.

When content does not fit, this aborts. It never shaves padding to make room —
that decision belongs to the author.
"""

import argparse
import hashlib
import json
import os
import re
import sys

CM_PER_PT = 2.54 / 72.27          # TeX pt, which is what \the\dimen reports


# --------------------------------------------------------------------------
# spec access
# --------------------------------------------------------------------------

def load_spec(path):
    with open(path) as fh:
        spec = json.load(fh)
    for required in ("page", "fonts", "type", "header", "bands"):
        if required not in spec:
            sys.exit(f"spec.json is missing the required '{required}' section")
    return spec


class Style:
    """Type scale, leading and the derived text widths."""

    def __init__(self, spec):
        self.type = spec["type"]
        self.leading_ratio = spec.get("leading_ratio", 1.18)
        self.explicit_leading = spec.get("leading", {})

    def pt(self, role):
        if role not in self.type:
            sys.exit(f"type scale has no role '{role}'")
        return float(self.type[role])

    def leading(self, role):
        if role in self.explicit_leading:
            return float(self.explicit_leading[role])
        return round(self.pt(role) * self.leading_ratio, 2)

    def font_cmd(self, role):
        """Font selection, with hyphenation disabled AFTER \\selectfont.

        Order matters: a font switch after \\hyphenchar resets it silently, so
        the poster starts hyphenating again with no warning. See
        references/typography.md.
        """
        return (f"\\fontsize{{{self.pt(role):g}}}{{{self.leading(role):g}}}"
                f"\\selectfont\\hyphenchar\\font=-1 ")


# --------------------------------------------------------------------------
# measurement keys
# --------------------------------------------------------------------------

def mkey(kind, body, width_cm, role, align):
    """Stable key for one measurable block.

    Every input that changes the rendered height is in the hash, so editing
    wording invalidates the entry automatically instead of silently reusing a
    stale height.  Alignment is included because measuring a centred block as
    left-aligned gives a different line count.
    """
    # \x1f separates fields so that ("a b","c") and ("a","b c") cannot
    # collide into one key.
    raw = "\x1f".join([kind, body, f"{width_cm:.4f}", role, align])
    return "k" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


class Measurements:
    """measure.txt, keyed by mkey(). A miss is fatal, never an estimate."""

    def __init__(self, path):
        self.path = path
        self.data = {}
        if not os.path.exists(path):
            sys.exit(f"{path} not found — run the measurement pass first "
                     f"(build.sh does this; do not call gen_poster.py alone)")
        pat = re.compile(r"^(\S+)\s+(-?[\d.]+)pt\s+(-?[\d.]+)pt\s+"
                         r"(-?[\d.]+)pt\s+(-?[\d.]+)pt\s*$")
        for line in open(path):
            m = pat.match(line.strip())
            if m:
                key, ytop, ybot, xr, xl = m.group(1), *map(float, m.groups()[1:])
                self.data[key] = {
                    "h_cm": (ytop - ybot) * CM_PER_PT,
                    "w_cm": (xr - xl) * CM_PER_PT,
                }

    def get(self, key, what):
        if key not in self.data:
            sys.exit(
                f"no measurement for {what} (key {key}).\n"
                f"The content changed since {self.path} was written. "
                f"Re-run the measurement pass — ./build.sh does this in order.\n"
                f"Do NOT add an estimated fallback here: an estimator left in "
                f"the layout path is how the last-line-descender overlap bug "
                f"came back twice.")
        return self.data[key]


# --------------------------------------------------------------------------
# geometry
# --------------------------------------------------------------------------

class Geometry:
    def __init__(self, spec):
        p = spec["page"]
        self.w = float(p["w_cm"])
        self.h = float(p["h_cm"])
        self.margin = float(p["margin_cm"])
        self.gutter = float(p.get("gutter_cm", 1.6))
        self.pad_x = float(p.get("card_pad_x_cm", 1.2))
        self.pad_top = float(p.get("card_pad_top_cm", 0.8))
        self.pad_bottom = float(p.get("card_pad_bottom_cm", 0.8))
        self.el_gap = float(p.get("element_gap_cm", 0.6))
        self.title_gap = float(p.get("card_title_gap_cm", 0.5))
        self.caption_gap = float(p.get("caption_gap_cm", 0.35))

    @property
    def measure(self):
        """Width of the live text area."""
        return self.w - 2 * self.margin

    @property
    def body_bottom(self):
        return self.h - self.margin

    def band_columns(self, band):
        """[(x_cm, w_cm)] for one band.

        Equal columns unless the band declares "widths" as relative shares —
        a 70:30 footer band is a real requirement and is not expressible by
        subdividing an equal grid.
        """
        n = len(band["columns"])
        avail = self.measure - (n - 1) * self.gutter
        shares = band.get("widths")
        if shares:
            if len(shares) != n:
                sys.exit(f"band has {n} columns but {len(shares)} widths")
            total = float(sum(shares))
            widths = [avail * float(s) / total for s in shares]
        else:
            widths = [avail / n] * n
        out, x = [], self.margin
        for w in widths:
            out.append((x, w))
            x += w + self.gutter
        return out


# --------------------------------------------------------------------------
# element and card heights
# --------------------------------------------------------------------------

def element_blocks(el, inner_w, style):
    """Measurable blocks an element contributes: [(kind, body, width, role, align)].

    Figures contribute only their caption; the image rectangle is a fixed size
    the author supplies and this never rescales it.
    """
    kind = el.get("type", "text")
    if kind == "text":
        return [("text", el["text"], inner_w, el.get("role", "body"),
                 el.get("align", "left"))]
    if kind == "bullets":
        # Measured as ONE block. Summing per-item heights loses itemsep/topsep.
        body = latex_itemize(el["items"])
        return [("bullets", body, inner_w, el.get("role", "body"), "left")]
    if kind == "figure":
        if el.get("caption"):
            w = float(el.get("caption_w_cm", el["w_cm"]))
            return [("caption", el["caption"], w, el.get("caption_role", "caption"),
                     el.get("caption_align", "left"))]
        return []
    sys.exit(f"unknown element type '{kind}'")


def element_height(el, inner_w, style, meas, geo):
    kind = el.get("type", "text")
    if kind == "figure":
        h = float(el["h_cm"])
        if el.get("caption"):
            # Reserve for a caption ONLY when there is a caption. Adding a fixed
            # caption reserve unconditionally wasted 1.2cm per figure and stayed
            # invisible until the fit assert became binding.
            #
            # This gap MUST be the same expression the emitter uses, or the
            # measured height and the drawn position drift apart silently.
            blocks = element_blocks(el, inner_w, style)
            k, body, w, role, align = blocks[0]
            h += style_gap(el, "caption_gap_cm", geo.caption_gap) + \
                meas.get(mkey(k, body, w, role, align), "a figure caption")["h_cm"]
        return h
    total = 0.0
    for k, body, w, role, align in element_blocks(el, inner_w, style):
        total += meas.get(mkey(k, body, w, role, align),
                          f"a {k} element")["h_cm"]
    return total


def style_gap(el, key, default):
    return float(el.get(key, default))


def card_height(card, col_w, geo, style, meas):
    inner_w = col_w - 2 * geo.pad_x
    h = geo.pad_top
    if card.get("title"):
        k = mkey("cardtitle", card["title"], inner_w,
                 card.get("title_role", "section"), "left")
        h += meas.get(k, f"card title {card.get('id')}")["h_cm"] + geo.title_gap
    els = card.get("elements", [])
    for i, el in enumerate(els):
        h += element_height(el, inner_w, style, meas, geo)
        if i < len(els) - 1:
            h += geo.el_gap
    return h + geo.pad_bottom


# --------------------------------------------------------------------------
# the solve
# --------------------------------------------------------------------------

def band_height(band, G, base):
    """Tallest column decides the band. Columns are chained with the same G."""
    tallest = 0.0
    for col in band["columns"]:
        cards = col.get("cards", [])
        col_h = sum(base[card["id"]] for card in cards)
        col_h += max(0, len(cards) - 1) * G
        tallest = max(tallest, col_h)
    return tallest


def required_height(G, spec, header_h, base):
    """Total height of the whole chain at gap G. Monotone increasing in G."""
    ratio = float(spec.get("header_gap_ratio", 1.2))
    total = header_h + ratio * G
    bands = spec["bands"]
    for band in bands:
        total += band_height(band, G, base)
    total += max(0, len(bands) - 1) * G
    return total


def solve_layout(spec, geo, header_h, base, flexible):
    """Return (G, card_heights) with the chain filling the page exactly.

    Where the leftover height goes is a DESIGN decision, not a technical one,
    so it is a spec knob rather than a hidden default:

      slack_to "gaps"   grow the single page-wide gap G. Boxes stay tight to
                        their content and air sits between them.
      slack_to "cards"  hold G at gap_min and grow the flexible cards. Tight
                        rhythm, roomier boxes.

    Both solves bisect. required_height is monotone in each knob because every
    coefficient is non-negative, so bisection is correct for any number of
    bands and columns — case analysis over 'which column is critical' does not
    generalise past two columns.
    """
    gap_min = float(spec.get("gap_min_cm", 1.2))
    avail = geo.body_bottom

    floor_need = required_height(gap_min, spec, header_h, base)
    if floor_need > avail + 1e-9:
        sys.exit(
            f"\nCONTENT DOES NOT FIT.\n"
            f"  needs {floor_need:.2f}cm at the minimum gap {gap_min:.2f}cm\n"
            f"  page has {avail:.2f}cm\n"
            f"  short by {floor_need - avail:.2f}cm\n\n"
            f"This build will not compress padding or leading to absorb it. "
            f"Cut content, reduce a font size in spec.json, or grow the page — "
            f"that is an author's decision, not the generator's.")

    mode = spec.get("slack_to", "gaps")
    if mode == "cards":
        def scaled(s):
            return {k: v * (1 + s) if flexible[k] else v for k, v in base.items()}

        def req(s):
            return required_height(gap_min, spec, header_h, scaled(s))

        lo, hi = 0.0, 1.0
        while req(hi) < avail and hi < 1e4:
            hi *= 2
        for _ in range(200):
            mid = (lo + hi) / 2
            if req(mid) < avail:
                lo = mid
            else:
                hi = mid
        return gap_min, scaled((lo + hi) / 2)

    if mode != "gaps":
        sys.exit(f"slack_to must be 'gaps' or 'cards', not '{mode}'")

    def req(g):
        return required_height(g, spec, header_h, base)

    lo, hi = gap_min, gap_min + 200.0
    if req(hi) < avail:
        sys.exit("the chain cannot be stretched to fill the page; "
                 "check that header_gap_ratio > 0 or that there are 2+ bands")
    for _ in range(200):
        mid = (lo + hi) / 2
        if req(mid) < avail:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2, base


def distribute_slack(band, G, base, band_h):
    """Give a short column's leftover to its own flexible cards.

    Gaps stay uniform across the whole page; slack lives inside the short
    column's cards where the fill gate can see it. Cards marked
    "flexible": false (a fixed-height callout banner) are excluded.
    """
    out = {}
    for col in band["columns"]:
        cards = col.get("cards", [])
        if not cards:
            continue
        col_h = sum(base[c["id"]] for c in cards) + max(0, len(cards) - 1) * G
        leftover = band_h - col_h
        flex = [c for c in cards if c.get("flexible", True)]
        flex_total = sum(base[c["id"]] for c in flex)
        for c in cards:
            h = base[c["id"]]
            if leftover > 1e-9 and c.get("flexible", True) and flex_total > 0:
                h += leftover * base[c["id"]] / flex_total
            out[c["id"]] = h
    return out


# --------------------------------------------------------------------------
# header
# --------------------------------------------------------------------------

def header_geometry(spec, geo, style, meas, measuring=False):
    """Solve the title size and the band height it implies.

    The title is scaled so it fills the measure exactly:
        title_pt = ref_pt * measure / natural_width_at_ref_pt
    A single line scales linearly, so its height scales by the same factor.
    Clamp it: the title is the one element that reaches the right margin, so it
    is the one that can break the ink bound.
    """
    h = spec["header"]
    ref_pt = style.pt("title")
    if measuring:
        return {"title_pt": ref_pt, "band_h": 0.0, "parts": {}}

    nat = meas.get(mkey("titlewidth", h["title"], 0.0, "title", "natural"),
                   "the title's natural width")
    scale = geo.measure / nat["w_cm"] if nat["w_cm"] > 0 else 1.0
    title_pt = ref_pt * scale
    max_pt = float(h.get("title_max_pt", 0)) or None
    if max_pt:
        title_pt = min(title_pt, max_pt)
        scale = title_pt / ref_pt
    title_h = nat["h_cm"] * scale

    parts = {"title": title_h}
    order = []
    for role in ("subtitle", "byline", "affiliation"):
        if h.get(role):
            k = mkey("hdr", h[role], geo.measure, role, h.get(role + "_align", "left"))
            parts[role] = meas.get(k, f"the header {role}")["h_cm"]
            order.append(role)

    gaps = h.get("gaps_as_title_fraction", [0.20, 0.34, 0.12])
    gaps = [g * title_h for g in gaps]
    top = float(h.get("top_margin_cm", 2.0))

    # Encoded rule, not decoration: when the top margin is smaller than the gaps
    # under it the title reads as pressed against the page edge.
    if gaps and top < max(gaps) - 1e-9:
        sys.exit(f"header top_margin_cm ({top:.2f}) is smaller than the largest "
                 f"internal gap ({max(gaps):.2f}). The title will read as "
                 f"pressed against the edge. Raise top_margin_cm.")

    rule_h = float(h.get("rule_h_cm", 0.18))
    rule_gap = float(h.get("rule_gap_cm", 0.6))
    band_h = top + title_h
    for i, role in enumerate(order):
        band_h += (gaps[i] if i < len(gaps) else gaps[-1]) + parts[role]
    band_h += rule_gap + rule_h

    return {"title_pt": title_pt, "title_h": title_h, "band_h": band_h,
            "parts": parts, "order": order, "gaps": gaps, "top": top,
            "rule_h": rule_h, "rule_gap": rule_gap}


# --------------------------------------------------------------------------
# LaTeX emission
# --------------------------------------------------------------------------

def latex_itemize(items):
    """A bullet list whose marker comes from the TEXT font.

    The default itemize label is $\\bullet$, which is math mode and drags in
    Computer Modern Symbol. The poster then embeds a face nobody chose: every
    geometric gate still passes, the render looks fine, and CMSY10 shows up in
    pdffonts next to Arial. Use \\textbullet so the marker is set in the
    poster's own face.
    """
    inner = "\n".join(f"  \\item {t}" for t in items)
    return ("\\begin{itemize}[label=\\textbullet, leftmargin=1.1em, "
            "itemsep=0.35em, parsep=0pt, topsep=0pt, partopsep=0pt]\n"
            f"{inner}\n\\end{{itemize}}")


def preamble(spec, geo, style):
    f = spec["fonts"]
    out = [
        "% GENERATED by gen_poster.py — edit spec.json, not this file.",
        "\\documentclass[a0paper,portrait,margin=0mm,innermargin=0mm,"
        "colspace=0mm,subcolspace=0mm,blockverticalspace=0mm]{tikzposter}",
        # tikzposter already loads geometry, so \usepackage[..]{geometry} is an
        # option clash. \geometry{} is the only way to set a non-A0 page.
        f"\\geometry{{paperwidth={geo.w}cm,paperheight={geo.h}cm,margin=0pt}}",
        "\\usepackage{fontspec}",
        "\\usepackage{graphicx}",
        "\\usepackage{enumitem}",
        f"\\setmainfont{{{f['main']}}}",
    ]
    if f.get("display"):
        out.append(f"\\newfontfamily\\displayfont{{{f['display']}}}")
    for name, hexval in spec.get("palette", {}).items():
        out.append(f"\\definecolor{{{name}}}{{HTML}}{{{hexval.lstrip('#').upper()}}}")
    out += [
        "\\usetitlestyle{Empty}",
        "\\usebackgroundstyle{Empty}",
        # tikzposter stamps a watermark into the bottom-right corner.
        "\\tikzposterlatexaffectionproofoff",
        "\\setlength{\\parindent}{0pt}",
        "\\hyphenpenalty=10000 \\exhyphenpenalty=10000",
    ]
    return "\n".join(out)


def at(geo, x, y):
    """Top-left cm -> tikzposter's own coordinate string.

    Do NOT use `current page.north west`. That node only resolves when the
    enclosing picture carries `remember picture`, and tikzposter's master
    picture does not. There is no error: every coordinate silently falls back
    to the picture origin, which is the page CENTRE, so the whole poster lands
    shifted half a page right and half a page up with the header off-canvas.
    It compiles, reports the right page size, and is completely wrong.

    tikzposter's origin is the page centre with y growing upward, so convert:
        cx = x - W/2        cy = H/2 - y
    """
    return f"({x - geo.w / 2:.4f}cm,{geo.h / 2 - y:.4f}cm)"


def node(geo, x, y, content, width=None, align="left", anchor="north west",
         color=None):
    """A bare node placed in tikzposter's body.

    NEVER wrap these in \\begin{tikzpicture}: tikzposter's body is already
    inside a master picture, and opening another one plus a custom \\fontsize
    blows pgf's input stack — or silently drops everything that follows.
    inner sep=0pt on every node: pgf's default pushes text ~0.28cm off its
    anchor at poster sizes, and the measurement pass will not see it.
    """
    opts = [f"anchor={anchor}", "inner sep=0pt"]
    if width is not None:
        opts.append(f"text width={width:.4f}cm")
        opts.append(f"align={align}")
    if color:
        opts.append(f"text={color}")
    return (f"\\node[{', '.join(opts)}] at {at(geo, x, y)}\n"
            f"  {{{content}}};")


def rect(geo, x, y, w, h, fill, radius=0.0):
    r = f", rounded corners={radius}cm" if radius else ""
    return (f"\\node[anchor=north west, inner sep=0pt, fill={fill}{r}, "
            f"minimum width={w:.4f}cm, minimum height={h:.4f}cm] at "
            f"{at(geo, x, y)} {{}};")


def emit_header(spec, geo, style, hg):
    h = spec["header"]
    pal = spec.get("palette", {})
    out = []
    if h.get("band_fill") and h["band_fill"] in pal:
        # Full bleed: this deliberately puts ink at the page edge. It removes
        # the trim safety the margin gives — confirm bleed with the printer.
        out.append(rect(geo, 0, 0, geo.w, hg["band_h"], h["band_fill"]))

    y = hg["top"]
    disp = "\\displayfont" if spec["fonts"].get("display") else ""
    lead = hg["title_pt"] * style.leading_ratio
    title_body = (f"{{{disp}\\fontsize{{{hg['title_pt']:.2f}}}{{{lead:.2f}}}"
                  f"\\selectfont\\hyphenchar\\font=-1 {h['title']}}}")
    out.append(node(geo, geo.margin, y, title_body,
                    color=h.get("title_color", "ink")))
    y += hg["title_h"]

    for i, role in enumerate(hg["order"]):
        y += hg["gaps"][i] if i < len(hg["gaps"]) else hg["gaps"][-1]
        body = f"{{{style.font_cmd(role)}{h[role]}}}"
        out.append(node(geo, geo.margin, y, body, width=geo.measure,
                        align=h.get(role + "_align", "left"),
                        color=h.get(role + "_color", "ink_soft")))
        y += hg["parts"][role]

    # The closing rule belongs INSIDE the band's last millimetres. Sitting below
    # it, the header reads as unterminated.
    rule_y = hg["band_h"] - hg["rule_h"]
    out.append(rect(geo, geo.margin, rule_y, geo.measure, hg["rule_h"],
                    h.get("rule_color", "accent")))
    return out


def emit_card(card, x, y, w, h, geo, style, meas, spec):
    pal = spec.get("palette", {})
    out = []
    fill = card.get("fill", "card" if "card" in pal else None)
    if fill:
        out.append(rect(geo, x, y, w, h, fill, float(card.get("radius_cm", 0.0))))

    inner_w = w - 2 * geo.pad_x
    cy = y + geo.pad_top
    if card.get("title"):
        role = card.get("title_role", "section")
        k = mkey("cardtitle", card["title"], inner_w, role, "left")
        body = f"{{{style.font_cmd(role)}\\bfseries {card['title']}}}"
        out.append(node(geo, x + geo.pad_x, cy, body, width=inner_w, align="left",
                        color=card.get("title_color", "ink")))
        cy += meas.get(k, "a card title")["h_cm"] + geo.title_gap

    els = card.get("elements", [])
    for i, el in enumerate(els):
        kind = el.get("type", "text")
        if kind == "figure":
            path = el["file"]
            fx = x + geo.pad_x + float(el.get("offset_x_cm", 0))
            out.append(
                f"\\node[anchor=north west, inner sep=0pt] at {at(geo, fx, cy)}\n"
                f"  {{\\includegraphics[width={float(el['w_cm']):.4f}cm,"
                f"height={float(el['h_cm']):.4f}cm]{{{path}}}}};")
            cy += float(el["h_cm"])
            if el.get("caption"):
                cy += style_gap(el, "caption_gap_cm", geo.caption_gap)
                crole = el.get("caption_role", "caption")
                cw = float(el.get("caption_w_cm", el["w_cm"]))
                out.append(node(geo, x + geo.pad_x, cy,
                                f"{{{style.font_cmd(crole)}{el['caption']}}}",
                                width=cw, align=el.get("caption_align", "left"),
                                color=el.get("caption_color", "ink_soft")))
                cy += meas.get(mkey("caption", el["caption"], cw, crole,
                                    el.get("caption_align", "left")),
                               "a figure caption")["h_cm"]
        else:
            role = el.get("role", "body")
            align = el.get("align", "left")
            if kind == "bullets":
                body_src = latex_itemize(el["items"])
                k = mkey("bullets", body_src, inner_w, role, "left")
            else:
                body_src = el["text"]
                k = mkey("text", body_src, inner_w, role, align)
            out.append(node(geo, x + geo.pad_x, cy,
                            f"{{{style.font_cmd(role)}{body_src}}}",
                            width=inner_w, align=align,
                            color=el.get("color", "ink")))
            cy += meas.get(k, f"a {kind} element")["h_cm"]
        if i < len(els) - 1:
            cy += geo.el_gap
    return out


# --------------------------------------------------------------------------
# passes
# --------------------------------------------------------------------------

def collect_measure_blocks(spec, geo, style):
    """Every measurable block, before any layout exists."""
    blocks = []
    h = spec["header"]
    blocks.append(("titlewidth", h["title"], 0.0, "title", "natural"))
    for role in ("subtitle", "byline", "affiliation"):
        if h.get(role):
            blocks.append(("hdr", h[role], geo.measure, role,
                           h.get(role + "_align", "left")))

    for band in spec["bands"]:
        for (_, col_w), col in zip(geo.band_columns(band), band["columns"]):
            inner_w = col_w - 2 * geo.pad_x
            for card in col.get("cards", []):
                if card.get("title"):
                    blocks.append(("cardtitle", card["title"], inner_w,
                                   card.get("title_role", "section"), "left"))
                for el in card.get("elements", []):
                    blocks.extend(element_blocks(el, inner_w, style))
    seen, out = set(), []
    for b in blocks:
        k = mkey(*b)
        if k not in seen:
            seen.add(k)
            out.append((k, b))
    return out


def write_measure_tex(spec, geo, style, path):
    """A tikzposter document with the SAME preamble as the poster.

    Two things that do not work and cost a round each:
      - \\savebox inside tikzposter's master picture returns garbage (a 24pt
        line measured 6.22pt) and compiles cleanly, so the wrong number
        propagates into the layout.
      - Measuring in a plain article with \\parbox comes out short, because a
        parbox lacks the strut pgf adds for anchor alignment.
    Measure with pgf's own coordinates, in the real preamble.
    """
    body = [preamble(spec, geo, style), "\\begin{document}",
            "\\newwrite\\measout",
            "\\immediate\\openout\\measout=measure.txt"]
    for key, (kind, text, width, role, align) in collect_measure_blocks(spec, geo, style):
        if align == "natural":
            disp = "\\displayfont" if spec["fonts"].get("display") else ""
            content = (f"{{{disp}\\fontsize{{{style.pt(role):g}}}"
                       f"{{{style.leading(role):g}}}\\selectfont"
                       f"\\hyphenchar\\font=-1 {text}}}")
            opts = "inner sep=0pt"
        else:
            content = f"{{{style.font_cmd(role)}{text}}}"
            opts = (f"inner sep=0pt, text width={width:.4f}cm, align={align}")
        body.append(f"\\node[{opts}] ({key}) at (0,0) {{{content}}};")
        # \y1 and \x1 are macros that already expand to a dimension string.
        # \the\y1 is a syntax error ("You can't use `the character 1' after
        # \the") — pgf's let bindings are not registers.
        body.append(
            f"\\path let \\p1=({key}.north), \\p2=({key}.south), "
            f"\\p3=({key}.east), \\p4=({key}.west) in \\pgfextra{{"
            f"\\immediate\\write\\measout{{{key} \\y1\\space\\y2"
            f"\\space\\x3\\space\\x4}}}};")
    body += ["\\immediate\\closeout\\measout", "\\end{document}"]
    with open(path, "w") as fh:
        fh.write("\n".join(body) + "\n")


def build(spec, geo, style, meas, tex_path, cards_path):
    hg = header_geometry(spec, geo, style, meas)

    base, flexible = {}, {}
    for band in spec["bands"]:
        for (_, col_w), col in zip(geo.band_columns(band), band["columns"]):
            for card in col.get("cards", []):
                if "id" not in card:
                    sys.exit("every card needs an 'id'")
                if card["id"] in base:
                    sys.exit(f"duplicate card id '{card['id']}'")
                base[card["id"]] = card_height(card, col_w, geo, style, meas)
                # A fixed-height callout must not be stretched by the solve.
                flexible[card["id"]] = card.get("flexible", True)

    G, base = solve_layout(spec, geo, hg["band_h"], base, flexible)

    lines = [preamble(spec, geo, style), "\\begin{document}"]
    lines += emit_header(spec, geo, style, hg)

    cards_out = []
    y = hg["band_h"] + float(spec.get("header_gap_ratio", 1.2)) * G
    for bi, band in enumerate(spec["bands"]):
        bh = band_height(band, G, base)
        heights = distribute_slack(band, G, base, bh)
        for j, ((x, col_w), col) in enumerate(
                zip(geo.band_columns(band), band["columns"])):
            cy = y
            for card in col.get("cards", []):
                ch = heights[card["id"]]
                lines += emit_card(card, x, cy, col_w, ch, geo, style, meas, spec)
                cards_out.append({
                    "id": card["id"], "band": bi, "column": j,
                    "x_cm": round(x, 4), "y_cm": round(cy, 4),
                    "w_cm": round(col_w, 4), "h_cm": round(ch, 4),
                    # A card that is MEANT to be sparse declares it here, with
                    # the reason, so the exemption is not later "fixed".
                    "fill_min": card.get("fill_min", 0.35),
                    "fill_min_reason": card.get("fill_min_reason", ""),
                })
                cy += ch + G
        y += bh + G
    lines.append("\\end{document}")

    with open(tex_path, "w") as fh:
        fh.write("\n".join(lines) + "\n")

    # Checkers read THIS, never a copy of these numbers. A checker holding its
    # own constant goes stale the moment a constant becomes derived.
    with open(cards_path, "w") as fh:
        json.dump({
            "page": {"w_cm": geo.w, "h_cm": geo.h, "margin_cm": geo.margin},
            "gap_cm": round(G, 4),
            "header_band_h_cm": round(hg["band_h"], 4),
            "body_top_cm": round(hg["band_h"] + float(
                spec.get("header_gap_ratio", 1.2)) * G, 4),
            "title_pt": round(hg["title_pt"], 2),
            "cards": cards_out,
        }, fh, indent=2)

    print(f"gap G          {G:.3f} cm")
    print(f"header band    {hg['band_h']:.3f} cm  (title {hg['title_pt']:.1f}pt)")
    print(f"cards          {len(cards_out)}")
    print(f"bottom of last {y - G:.3f} cm  (page bottom {geo.body_bottom:.3f})")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spec", default="spec.json")
    ap.add_argument("--measure", action="store_true",
                    help="emit measure.tex instead of the poster")
    ap.add_argument("--out", default="poster.tex")
    ap.add_argument("--cards", default="cards.json")
    ap.add_argument("--measure-out", default="measure.tex")
    ap.add_argument("--measure-in", default="measure.txt")
    a = ap.parse_args()

    spec = load_spec(a.spec)
    geo, style = Geometry(spec), Style(spec)
    if a.measure:
        write_measure_tex(spec, geo, style, a.measure_out)
        print(f"wrote {a.measure_out}")
        return
    build(spec, geo, style, Measurements(a.measure_in), a.out, a.cards)


if __name__ == "__main__":
    main()
