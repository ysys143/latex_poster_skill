#!/usr/bin/env python3
"""Measure where ink actually lands in a rendered poster PDF.

Absolute-placement posters fail silently: the compiler never warns that a box
is 2cm too wide, that a caption sits on top of a figure, or that half a band is
empty. The rendered raster is the only ground truth. This reads it.

    inspect_region.py POSTER.pdf bounds  --y 15.3 118.9
    inspect_region.py POSTER.pdf rows    --rect 2.5 67.8 81.6 97.6
    inspect_region.py POSTER.pdf density --rect 2.5 67.8 81.6 97.6 --step 0.4
    inspect_region.py POSTER.pdf columns --y 0 15.3 --edges 2.5,20,40,55,66,81.6

All coordinates are centimetres from the page's TOP-LEFT corner.

Page size is read from the PDF, never assumed. An earlier version of this tool
carried `A0_W, A0_H = 84.1, 118.9` as module constants; every coordinate it
reported for an A1 or 36x48in poster was wrong by the ratio of the page sizes,
silently and plausibly. A checker that holds its own copy of a number the build
owns is a checker that goes stale.

Standard library only. Requires `pdftoppm` and `pdfinfo` on PATH — on macOS with
BasicTeX that means `export PATH="/Library/TeX/texbin:$PATH"` first.

Thresholds: page white is 255. A cream band renders around 244 and a card tint
around 251 — both are BACKGROUND, not ink. The default --thr 235 excludes them.
Raise it only when deliberately measuring a tint's extent; treating a tint as
ink once produced a confident 84.05cm right-margin reading on a poster whose
ink actually stopped at 81.59.

Pick the right subcommand:
  rows     "do these two things collide, and where are the voids"
  density  "does this region read as empty" — a row can carry ink across 5% of
           its width and still look like a hole to a reader
  bounds   "is anything past the margin"
  columns  "which part of a band is dead space"
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile


def page_size_cm(pdf):
    """(w_cm, h_cm) from the PDF itself."""
    out = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True,
                         check=True).stdout
    m = re.search(r"Page size:\s+([\d.]+) x ([\d.]+) pts", out)
    if not m:
        sys.exit(f"could not read a page size from `pdfinfo {pdf}`")
    pt_per_cm = 72.0 / 2.54
    return float(m.group(1)) / pt_per_cm, float(m.group(2)) / pt_per_cm


def render(pdf, dpi):
    """Rasterise page 1 to greyscale -> (w, h, pixels, cm_per_px_x, cm_per_px_y)."""
    page_w, page_h = page_size_cm(pdf)
    tmp = tempfile.mkdtemp()
    stem = os.path.join(tmp, "p")
    subprocess.run(["pdftoppm", "-gray", "-r", str(dpi), "-singlefile", "-f", "1",
                    "-l", "1", pdf, stem], check=True)
    data = open(stem + ".pgm", "rb").read()
    vals, i = [], 2
    while len(vals) < 3:                       # width, height, maxval
        while data[i:i + 1].isspace():
            i += 1
        if data[i:i + 1] == b"#":
            while data[i:i + 1] not in (b"\n", b""):
                i += 1
            continue
        j = i
        while not data[j:j + 1].isspace():
            j += 1
        vals.append(int(data[i:j]))
        i = j
    w, h = vals[0], vals[1]
    return w, h, data[i + 1:], page_w / w, page_h / h


def clamp_cols(a_x0, a_x1, cx, w):
    return max(0, int(a_x0 / cx)), min(int(a_x1 / cx), w)


def clamp_rows(a_y0, a_y1, cy, h):
    return max(0, int(a_y0 / cy)), min(int(a_y1 / cy), h)


def row_has_ink(px, w, y, x0, x1, thr):
    row = px[y * w:(y + 1) * w]
    return any(row[x] < thr for x in range(x0, x1))


def cmd_bounds(a, w, h, px, cx, cy):
    x0, x1 = clamp_cols(a.x[0], a.x[1], cx, w)
    left, right = w, 0
    for y in range(*clamp_rows(a.y[0], a.y[1], cy, h)):
        row = px[y * w:(y + 1) * w]
        xl = next((x for x in range(x0, x1) if row[x] < a.thr), None)
        if xl is None:
            continue
        xr = next(x for x in range(x1 - 1, x0 - 1, -1) if row[x] < a.thr)
        left, right = min(left, xl), max(right, xr)
    if right == 0:
        print("(no ink in range)")
        return
    print(f"y {a.y[0]:.2f}~{a.y[1]:.2f}cm   ink left {left * cx:6.2f}cm"
          f"   right {right * cx:6.2f}cm   width {(right - left) * cx:.2f}cm")


def cmd_rows(a, w, h, px, cx, cy):
    x0, x1 = clamp_cols(a.rect[0], a.rect[2], cx, w)
    segs, run = [], None
    for y in range(*clamp_rows(a.rect[1], a.rect[3], cy, h)):
        if row_has_ink(px, w, y, x0, x1, a.thr):
            if run is None:
                run = y * cy
        elif run is not None:
            if (y - 1) * cy - run >= a.minh:
                segs.append((run, (y - 1) * cy))
            run = None
    if run is not None:
        segs.append((run, a.rect[3]))
    if not segs:
        print("(no ink in rect)")
        return
    prev = None
    for s, e in segs:
        gap = f"   gap before {s - prev:5.2f}" if prev is not None else ""
        print(f"ink {s:6.2f} ~ {e:6.2f}   h {e - s:5.2f}{gap}")
        prev = e
    print(f"trailing space to {a.rect[3]:.2f}: {a.rect[3] - segs[-1][1]:.2f}cm")


def cmd_density(a, w, h, px, cx, cy):
    x0, x1 = clamp_cols(a.rect[0], a.rect[2], cx, w)
    span = max(1, x1 - x0)
    prev = None
    for y in range(*clamp_rows(a.rect[1], a.rect[3], cy, h)):
        ycm = y * cy
        if prev is not None and ycm - prev < a.step:
            continue
        row = px[y * w:(y + 1) * w]
        n = sum(1 for x in range(x0, x1) if row[x] < a.thr)
        d = n / span * 100
        print(f"{ycm:7.2f} {d:5.1f}%  {'#' * int(d / 2)}")
        prev = ycm


def cmd_columns(a, w, h, px, cx, cy):
    edges = [float(v) for v in a.edges.split(",")]
    y0, y1 = clamp_rows(a.y[0], a.y[1], cy, h)
    for lo, hi in zip(edges, edges[1:]):
        x0, x1 = clamp_cols(lo, hi, cx, w)
        tot = ink = 0
        for y in range(y0, y1):
            row = px[y * w:(y + 1) * w]
            for x in range(x0, x1):
                tot += 1
                if row[x] < a.thr:
                    ink += 1
        pct = ink / tot * 100 if tot else 0.0
        print(f"x {lo:5.1f}~{hi:5.1f}   {pct:5.1f}%")


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("pdf")
    p.add_argument("--dpi", type=int, default=100)
    p.add_argument("--thr", type=int, default=235,
                   help="below this grey value is ink (default 235 excludes "
                        "cream ~244 and card ~251 backgrounds)")
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("bounds", help="leftmost/rightmost ink over a y-range")
    b.add_argument("--y", nargs=2, type=float, required=True, metavar=("Y0", "Y1"))
    b.add_argument("--x", nargs=2, type=float, default=None, metavar=("X0", "X1"))

    r = sub.add_parser("rows", help="ink bands and the gaps between them")
    r.add_argument("--rect", nargs=4, type=float, required=True,
                   metavar=("X0", "Y0", "X1", "Y1"))
    r.add_argument("--minh", type=float, default=0.15,
                   help="ignore bands thinner than this (cm)")

    d = sub.add_parser("density", help="per-row ink coverage inside a rect")
    d.add_argument("--rect", nargs=4, type=float, required=True,
                   metavar=("X0", "Y0", "X1", "Y1"))
    d.add_argument("--step", type=float, default=0.4, help="row sampling step (cm)")

    c = sub.add_parser("columns", help="ink coverage per x-band over a y-range")
    c.add_argument("--y", nargs=2, type=float, required=True, metavar=("Y0", "Y1"))
    c.add_argument("--edges", required=True,
                   help="comma-separated x edges, e.g. 2.5,20,40,55,66,81.6")

    a = p.parse_args()
    if not os.path.exists(a.pdf):
        sys.exit(f"no such file: {a.pdf}")
    page_w, page_h = page_size_cm(a.pdf)
    if a.cmd == "bounds" and a.x is None:
        a.x = [0.0, page_w]
    w, h, px, cx, cy = render(a.pdf, a.dpi)
    print(f"{a.pdf}  page {page_w:.2f} x {page_h:.2f} cm  "
          f"{w}x{h}px @ {a.dpi}dpi  (1px = {cx * 10:.2f}mm)  thr={a.thr}\n")
    {"bounds": cmd_bounds, "rows": cmd_rows,
     "density": cmd_density, "columns": cmd_columns}[a.cmd](a, w, h, px, cx, cy)


if __name__ == "__main__":
    main()
