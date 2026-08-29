#!/usr/bin/env python3
"""Print preflight: page box, font embedding, Type 3, image resolution.

    preflight.py poster.pdf [--dpi-min 150] [--expect 84.1x118.9]

These are the checks a print shop applies, run before the shop does. Each one
catches a class the others cannot, and two of them catch failures that are
invisible on screen:

  Type 3 fonts are bitmaps. At A0 they print with visibly ragged edges and are
  routinely rejected. Some poster classes emit them by default.

  fontspec substitutes silently. A family name that is slightly wrong produces
  no error at all — the poster compiles, passes every geometric check, and is
  set in the wrong face. So this prints the faces that were actually embedded
  and expects a human to confirm they are the intended ones. No tool can check
  that for you.
"""
import argparse
import re
import subprocess
import sys

PT_PER_CM = 72.0 / 2.54


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"`{' '.join(cmd)}` failed:\n{r.stderr.strip()}")
    return r.stdout


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf")
    ap.add_argument("--dpi-min", type=float, default=150.0)
    ap.add_argument("--expect", help="expected page size in cm, e.g. 84.1x118.9")
    a = ap.parse_args()

    fails = []
    info = run(["pdfinfo", a.pdf])

    pages = int(re.search(r"^Pages:\s+(\d+)", info, re.M).group(1))
    print(f"pages          {pages}" + ("" if pages == 1 else "   FAIL: expected 1"))
    if pages != 1:
        fails.append("pages")

    m = re.search(r"Page size:\s+([\d.]+) x ([\d.]+) pts", info)
    w_pt, h_pt = float(m.group(1)), float(m.group(2))
    w_cm, h_cm = w_pt / PT_PER_CM, h_pt / PT_PER_CM
    line = f"page size      {w_cm:.2f} x {h_cm:.2f} cm  ({w_pt:.2f} x {h_pt:.2f} pt)"
    if a.expect:
        ew, eh = (float(v) for v in a.expect.lower().split("x"))
        if abs(w_cm - ew) > 0.05 or abs(h_cm - eh) > 0.05:
            line += f"   FAIL: expected {ew} x {eh} cm"
            fails.append("page size")
    print(line)

    rot = re.search(r"^Page rot:\s+(\d+)", info, re.M)
    if rot and rot.group(1) != "0":
        print(f"rotation       {rot.group(1)}   FAIL: must be 0")
        fails.append("rotation")

    fonts = run(["pdffonts", a.pdf]).strip().splitlines()
    rows = fonts[2:] if len(fonts) > 2 else []
    type3 = [r for r in rows if "Type 3" in r]
    unemb = [r for r in rows if re.search(r"\bno\b\s+\w+\s+\w+\s+\d+\s+\d+\s*$", r)]
    print(f"\nfonts          {len(rows)} embedded faces")
    for r in rows:
        print(f"  {r.split()[0]}")
    print("  ^ confirm these are the faces you INTENDED — fontspec falls back "
          "to a substitute with no error")
    if type3:
        print(f"FAIL: {len(type3)} Type 3 (bitmap) font(s). Add "
              f"\\usepackage{{lmodern}} + \\usepackage[T1]{{fontenc}}, or use "
              f"fontspec with a real system face.")
        fails.append("Type 3")
    if unemb:
        print(f"FAIL: {len(unemb)} font(s) not embedded")
        fails.append("embedding")

    imgs = run(["pdfimages", "-list", a.pdf]).strip().splitlines()
    low = []
    print(f"\nimages         {max(0, len(imgs) - 2)}")
    for row in imgs[2:]:
        f = row.split()
        if len(f) < 15:
            continue
        try:
            x_dpi, y_dpi = float(f[12]), float(f[13])
        except ValueError:
            continue
        if min(x_dpi, y_dpi) < a.dpi_min:
            low.append((f[0], x_dpi, y_dpi))
    if low:
        for page, x, y in low:
            print(f"  LOW  {x:.0f}x{y:.0f} dpi on page {page}")
        print(f"FAIL: {len(low)} image(s) below {a.dpi_min:.0f} dpi. Do not "
              f"upscale them in LaTeX — that changes nothing about the pixels. "
              f"Re-render the source figure at the placed size.")
        fails.append("image dpi")
    else:
        print(f"  all at or above {a.dpi_min:.0f} dpi")

    print("\nnot checked by any tool — decide these with the printer:")
    print("  colour   the file is RGB. Saturated accents can dull noticeably "
          "in CMYK; ask for a proof if the shop converts.")
    print("  bleed    a full-bleed band puts ink at the page edge, which "
          "removes the trim safety a margin gives.")
    print("  physical print a section at 100% on A4 and read the axis labels "
          "on paper. Screen contrast at reduced scale does not predict paper.")

    print(f"\n{len(fails)} failing check(s)" + (f": {', '.join(fails)}" if fails else ""))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
