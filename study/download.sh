#!/bin/sh
# Fetch the study's official files, each source into its own folder with a SOURCE.txt.
#   sh download.sh "/path/to/snifftest-study-data"
# Plain requests only. If a server refuses, the file goes on the "download by hand" list; nothing is worked around.
set -u
ROOT="$1"
TODAY=$(date +%Y-%m-%d)
FAILED=""

get() {  # folder, file name, url, licence words
  dir="$ROOT/$1"; mkdir -p "$dir"
  if [ ! -s "$dir/$2" ]; then
    if ! curl -fsSL --retry 2 -o "$dir/$2" "$3"; then
      rm -f "$dir/$2"; FAILED="$FAILED\n$1/$2  <-  $3"
      return
    fi
  fi
  size=$(wc -c < "$dir/$2" | tr -d ' ')
  sum=$(shasum -a 256 "$dir/$2" | cut -d' ' -f1)
  printf 'file: %s\nurl: %s\nfetched: %s\nsize: %s bytes\nsha256: %s\nlicence words on the site: %s\n\n' "$2" "$3" "$TODAY" "$size" "$sum" "$4" >> "$dir/SOURCE.txt.new"
}
finish() { for d in "$ROOT"/*/; do [ -f "$d/SOURCE.txt.new" ] && mv "$d/SOURCE.txt.new" "$d/SOURCE.txt"; done; }

PKW23=https://sejmsenat2023.pkw.gov.pl/sejmsenat2023/data/csv
PKW25=https://prezydent2025.pkw.gov.pl/prezydent2025/data/csv
PL='page footer: "Wszelkie prawa zastrzezone" (all rights reserved); no open licence stated. Official results of the National Electoral Commission.'
FR='dataset page: licence not specified; site footer: Licence Ouverte 2.0 unless stated otherwise. Ministere de l Interieur.'
DE='imprint: "Vervielfaeltigung und Verbreitung, auch auszugsweise, mit Quellennachweis gestattet". Die Bundeswahlleiterin, Wiesbaden 2025.'

get pl-2023-sejm-senat wyniki_gl_na_listy_po_obwodach_sejm_csv.zip "$PKW23/wyniki_gl_na_listy_po_obwodach_sejm_csv.zip" "$PL"
get pl-2023-sejm-senat wyniki_gl_na_kandydatow_po_obwodach_senat_csv.zip "$PKW23/wyniki_gl_na_kandydatow_po_obwodach_senat_csv.zip" "$PL"
get pl-2023-sejm-senat kandydaci_senat_csv.zip "$PKW23/kandydaci_senat_csv.zip" "$PL"
get pl-2023-sejm-senat obwody_glosowania_csv.zip "$PKW23/obwody_glosowania_csv.zip" "$PL"
get fr-2022-presidentielle resultats-par-niveau-burvot-t1-france-entiere.txt "https://www.data.gouv.fr/api/1/datasets/r/79b5cac4-4957-486b-bbda-322d80868224" "$FR"
get fr-2022-presidentielle resultats-par-niveau-burvot-t2-france-entiere.txt "https://www.data.gouv.fr/api/1/datasets/r/4dfd05a9-094e-4043-8a19-43b6b6bbe086" "$FR"
get nl-2023-tweede-kamer tk2023_csv.zip "https://data.overheid.nl/sites/default/files/dataset/e3fe6e42-06ab-4559-a466-a32b04247f68/resources/Verkiezingsuitslag%20Tweede%20Kamer%202023%20%28CSV%20formaat%29.zip" "CC-0 (1.0). Kiesraad, via data.overheid.nl."
get pl-2025-prezydent protokoly_po_obwodach_csv.zip "$PKW25/protokoly_po_obwodach_csv.1758650309.zip" "$PL"
get pl-2025-prezydent protokoly_po_obwodach_w_drugiej_turze_csv.zip "$PKW25/protokoly_po_obwodach_w_drugiej_turze_csv.1758650309.zip" "$PL"
get pl-2025-prezydent obwody_glosowania_w_drugiej_turze_csv.zip "$PKW25/obwody_glosowania_w_drugiej_turze_csv.1758650309.zip" "$PL"
get pl-2025-prokuratura Tabela_OKW_z_6_sierpnia_2025_r.xlsx "https://www.gov.pl/attachment/bdbcb044-479b-49b6-9e66-c92ae241616c" "government page (gov.pl/web/prokuratura-krajowa/wybory-prezydenckie); no licence words seen. Prokuratura Krajowa, corrected table of 6 August 2025."
get de-2025-bundestag btw25_wbz.zip "https://www.bundeswahlleiterin.de/dam/jcr/e79a7bd3-0607-4e87-9752-8e601e299e00/btw25_wbz.zip" "$DE"
finish
if [ -n "$FAILED" ]; then printf 'COULD NOT FETCH (download by hand):%b\n' "$FAILED"; exit 1; fi
echo "all fetched into $ROOT"
