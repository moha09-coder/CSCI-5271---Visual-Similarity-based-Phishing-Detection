#!/usr/bin/env bash
# Download PhishIntention model weights (~1.7 GB) from Zenodo into model/models/.
# Source: Ji & Kim 2025, "Evaluating ... Visual Similarity-based Phishing Detection Models"
#         Zenodo record 14668190, file used_models.zip
set -e
cd "$(dirname "$0")"
URL="https://zenodo.org/records/14668190/files/used_models.zip?download=1"

echo "Downloading used_models.zip (~1.7 GB)..."
if command -v wget >/dev/null; then wget -c -O used_models.zip "$URL"
else curl -L -o used_models.zip "$URL"; fi

echo "Extracting the PhishIntention weights into model/models/ ..."
mkdir -p model/models
unzip -o -j used_models.zip '11_code/reproduce_phishintention/trained_models/*' -d model/models

echo "Done. model/models now holds:"
ls -1 model/models
echo "(you can delete used_models.zip)"
