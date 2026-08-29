#!/usr/bin/env python3
"""Card gate: overflow, gap uniformity, and fill — measured off the render.

    check_layout.py poster.pdf cards.json

Every rectangle comes from cards.json, which the GENERATOR emits. Nothing here
holds its own copy of a layout number. That is the whole point: the moment a
constant becomes a derived value, any checker carrying the old constant starts
reporting confident nonsense. A checker that excluded the header using a
hardcoded 12.4cm kept passing after the band grew to 15.25cm, and read the
header's tail as body ink.

Known blind spot, stated so the gate set can be trusted: this sees only card
BOUNDARIES. An element overlapping another *inside* a card passes here. Those
have to be caught in the generator, by reserving each element's rectangle and
asserting a minimum clearance between every pair — not merely non-intersection,
because a 0.08cm overlap and a 0.00cm touch both read as broken in print.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from inspect_region import render, page_size_cm       # noqa: E402

TOL = 0.05          # cm; below one raster pixel at 100dpi, so not a real signal


def ink_bbox(px, w, h, cx, cy, rect, thr):
    """(top, bottom, left, right) of ink inside a cm rect, or None."""
    x0, x1 = max(0, int(rect[0] / cx)), min(int(rect[2] / cx), w)
    y0, y1 = max(0, int(rect[1] / cy)), min(int(rect[3] / cy), h)
    top = bot = left = right = None
    for y in range(y0, y1):
        row = px[y * w:(y + 1) * w]
        xs = [x for x in range(x0, x1) if row[x] < thr]
        if not xs:
            continue
        if top is None:
            top = y
        bot = y
        left = xs[0] if left is None else min(left, xs[0])
        right = xs[-1] if right is None else max(right, xs[-1])
    if top is None:
        return None
    return top * cy, bot * cy, left * cx, right * cx


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    pdf, cards_path = sys.argv[1], sys.argv[2]
    layout = json.load(open(cards_path))
    cards = layout["cards"]

    page_w, page_h = page_size_cm(pdf)
    spec_page = layout.get("page", {})
    if spec_page:
        dw = abs(page_w - float(spec_page["w_cm"]))
        dh = abs(page_h - float(spec_page["h_cm"]))
        if dw > 0.05 or dh > 0.05:
            print(f"FAIL  page  rendered {page_w:.2f}x{page_h:.2f}cm but the "
                  f"build intended {spec_page['w_cm']}x{spec_page['h_cm']}cm")

    w, h, px, cx, cy = render(pdf, 100)
    margin = float(spec_page.get("margin_cm", 0))
    failures = 0

    print(f"{len(cards)} cards   gap {layout.get('gap_cm')}cm   "
          f"body top {layout.get('body_top_cm')}cm\n")
    print(f"{'card':<14}{'fill':>7}{'min':>7}   {'top':>6}{'bot':>7}"
          f"{'left':>7}{'right':>7}   clearance (cm)")

    for c in cards:
        rect = (c["x_cm"], c["y_cm"], c["x_cm"] + c["w_cm"], c["y_cm"] + c["h_cm"])
        bb = ink_bbox(px, w, h, cx, cy, rect, 235)
        if bb is None:
            print(f"{c['id']:<14}   EMPTY — no ink inside the card rectangle")
            failures += 1
            continue
        top, bot, left, right = bb
        clear_t, clear_b = top - c["y_cm"], (c["y_cm"] + c["h_cm"]) - bot
        clear_l, clear_r = left - c["x_cm"], (c["x_cm"] + c["w_cm"]) - right
        # Vertical fill: the reading that matters is "does the box end long
        # after its content does", which is a y question, not an area one.
        fill = (bot - top) / c["h_cm"]
        fmin = float(c.get("fill_min", 0.0))
        bad = []
        for name, v in (("top", clear_t), ("bottom", clear_b),
                        ("left", clear_l), ("right", clear_r)):
            if v < -TOL:
                bad.append(f"{name} overflow {-v:.2f}")
        if fill < fmin - 1e-9:
            bad.append(f"fill {fill:.0%} < {fmin:.0%}")
        print(f"{c['id']:<14}{fill:>6.0%}{fmin:>7.0%}   {clear_t:>6.2f}"
              f"{clear_b:>7.2f}{clear_l:>7.2f}{clear_r:>7.2f}"
              + ("   " + "; ".join(bad) if bad else ""))
        if bad:
            failures += 1
        if fill < fmin - 1e-9 and c.get("fill_min_reason"):
            print(f"{'':14}  note: {c['fill_min_reason']}")

    # Gap uniformity within each column, and between bands.
    print()
    by_col = {}
    for c in cards:
        by_col.setdefault((c["band"], c["column"]), []).append(c)
    gaps = []
    for key, group in sorted(by_col.items()):
        group.sort(key=lambda c: c["y_cm"])
        for a, b in zip(group, group[1:]):
            gaps.append((f"{a['id']}->{b['id']}", b["y_cm"] - (a["y_cm"] + a["h_cm"])))
    bands = {}
    for c in cards:
        bands.setdefault(c["band"], []).append(c)
    order = sorted(bands)
    for i, j in zip(order, order[1:]):
        bottom = max(c["y_cm"] + c["h_cm"] for c in bands[i])
        top = min(c["y_cm"] for c in bands[j])
        gaps.append((f"band{i}->band{j}", top - bottom))
    if gaps:
        vals = [g for _, g in gaps]
        spread = max(vals) - min(vals)
        for name, g in gaps:
            print(f"gap  {name:<26}{g:6.2f}")
        print(f"gap  {'spread':<26}{spread:6.2f}"
              + ("   FAIL: gaps are not uniform" if spread > 0.05 else ""))
        if spread > 0.05:
            failures += 1

    # Ink bounds over the body only. The lower edge comes from the build, never
    # from memory — a full-bleed header band would otherwise be read as body ink.
    body_top = float(layout.get("body_top_cm", 0))
    bb = ink_bbox(px, w, h, cx, cy, (0, body_top, page_w, page_h), 235)
    if bb and margin:
        _, _, left, right = bb
        ok = left >= margin - TOL and right <= page_w - margin + TOL
        print(f"\nink  body left {left:.2f}  right {right:.2f}  "
              f"(margin {margin:.2f}, page {page_w:.2f})  "
              f"{'ok' if ok else 'FAIL: ink past the margin'}")
        if not ok:
            failures += 1

    print(f"\n{failures} failing check(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
