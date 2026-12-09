#!/usr/bin/env bash
# Download the datasets from Zenodo (record 14668190) into ./data and arrange the layout the
# run scripts expect. Big files: expand277 ~243 MB, phishing4190 ~1 GB.
#
# Expected final layout (both detectors read this):
#   data/targetlist/expand277/<Brand>/...        (brand reference list)
#   data/phishing4190/phishing4190_2.csv
#   data/phishing4190/apwg_sample_4190/...
# Optional extras for the benign / visible / perturbed sets (uncomment EXTRAS below):
#   data/security_project_extra/...
set -e
cd "$(dirname "$0")"
mkdir -p data
BASE="https://zenodo.org/records/14668190/files"

fetch () {  # fetch <file.zip>
  local f="$1"
  echo "Downloading $f ..."
  if command -v wget >/dev/null; then wget -c -O "data/$f" "$BASE/$f?download=1"
  else curl -L -o "data/$f" "$BASE/$f?download=1"; fi
  echo "Extracting $f ..."; unzip -oq "data/$f" -d data/
}

fetch expand277.zip
fetch phishing4190.zip

# EXTRAS (benign_28 / visible_185 / perturbed_7 reference images) — large, uncomment if needed:
# for z in crawl_benign.zip archive100.zip perturbated_dataset.zip visible_dataset2.zip failed_example_csv.zip; do fetch "$z"; done

# Normalise the targetlist path to data/targetlist/expand277
mkdir -p data/targetlist
if [ -d data/expand277 ] && [ ! -d data/targetlist/expand277 ]; then mv data/expand277 data/targetlist/; fi

echo
echo "Check the layout matches the header of this script:"
echo "  data/targetlist/expand277  -> $( [ -d data/targetlist/expand277 ] && echo OK || echo MISSING )"
echo "  data/phishing4190          -> $( [ -d data/phishing4190 ] && echo OK || echo 'MISSING (check the zip contents and move into place)' )"
