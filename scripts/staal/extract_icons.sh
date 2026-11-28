#!/bin/sh
# Cut the category pictograms 1–34 out of Staal's category cards (one per page) into
# scripts/staal/icons/<number>.webp (make_staal_deck.py copies the ones a deck uses): the page without its number badge, the
# background made transparent from the edges (so white eyes stay white), trimmed, 240 px high.
# Needs poppler and ImageMagick.
#
# Usage: sh scripts/staal/extract_icons.sh Staal-Categoriekaarten-spelling-pictogrammen-A3.pdf
# (https://www.onderwijsvanmorgen.nl/wp-content/uploads/2021/04/Staal-Categoriekaarten-spelling-pictogrammen-A3.pdf)
set -eu
pdf="$1"
out="$(dirname "$0")/icons"
tmp="$(mktemp -d)"
mkdir -p "$out"
for n in $(seq 1 34); do
  pdftoppm -r 150 -png -f "$n" -l "$n" -singlefile "$pdf" "$tmp/page"
  magick "$tmp/page.png" -crop 100%x72%+0+0 +repage -alpha set -bordercolor white -border 4 \
    -fuzz 8% -fill none -draw "color 0,0 floodfill" -shave 4x4 -trim +repage \
    -resize 'x240>' -quality 90 "$out/$n.webp"
done
rm -r "$tmp"
echo "wrote $out"
