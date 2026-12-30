#!/usr/bin/env bash
# Fetch the Doctor-Patient Indic Speech Dataset (CC BY 4.0) - only the Kannada files are used here.
set -euo pipefail
mkdir -p data/dpisd && cd data/dpisd
git clone --depth 1 https://github.com/bala-ceg/doctor-patient-indic-speech-dataset.git repo
mkdir -p audio/kannada transcripts/kannada transcripts/english
cp repo/audio/kannada/* audio/kannada/ ; cp repo/transcripts/kannada/* transcripts/kannada/ ; cp repo/transcripts/english/* transcripts/english/
echo "Kannada conversations available: $(ls audio/kannada | wc -l)"
