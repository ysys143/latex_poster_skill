#!/usr/bin/env bash
# Four-stage pipeline. Run it whole; never call gen_poster.py on its own.
#
#   gen --measure -> measure.tex -> engine -> measure.txt
#                 -> gen        -> poster.tex -> engine x2 -> poster.pdf + cards.json
#
# The measurement pass is not optional and a stale measure.txt is worse than a
# missing one: it silently positions text using heights that belong to older
# wording. gen_poster.py aborts on a missing key rather than estimating, which
# is what makes running this in order safe.
set -euo pipefail

cd "$(dirname "$0")"
export PATH="/Library/TeX/texbin:$PATH"

SPEC="${SPEC:-spec.json}"
ENGINE="${ENGINE:-lualatex}"

command -v "$ENGINE" >/dev/null || {
  echo "no $ENGINE on PATH. BasicTeX lives in /Library/TeX/texbin." >&2
  exit 1
}

run_tex() {   # run_tex <file> <logfile>
  if ! "$ENGINE" -interaction=nonstopmode -halt-on-error "$1" >"$2" 2>&1; then
    echo "--- $ENGINE failed on $1 ---" >&2
    grep -nE '^!|^l\.[0-9]' "$2" | head -20 >&2
    exit 1
  fi
}

echo "[1/4] measurement source"
python3 gen_poster.py --spec "$SPEC" --measure

echo "[2/4] measuring text"
run_tex measure.tex measure.build.log
[ -s measure.txt ] || { echo "measure.txt is empty — the measuring pass wrote nothing" >&2; exit 1; }
echo "      $(wc -l <measure.txt | tr -d ' ') blocks measured"

echo "[3/4] layout"
python3 gen_poster.py --spec "$SPEC"

echo "[4/4] typesetting"
# Twice: the first pass writes the aux data that page-anchored nodes resolve
# against, so a single pass places everything at the origin.
run_tex poster.tex poster.build.log
run_tex poster.tex poster.build.log

# Overwrite in place. Deleting the PDF first leaves an open viewer showing the
# old file forever — on macOS `rm` may move it to the Trash, where the viewer's
# handle keeps following it and keeps auto-refreshing a stale poster.
pdftoppm -png -r 40 -singlefile poster.pdf preview

echo
echo "poster.pdf + preview.png + cards.json"
pdfinfo poster.pdf | grep -iE 'pages|page size'
