#!/bin/bash
# Daily refresh: bash run.sh <workdir>   (collector files sit next to this script)
# Produces <workdir>/site/data/ads.json and <workdir>/site/img/<brand>.json
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"; W="${1:-$HERE/../work}"
mkdir -p "$W/run" "$W/site"
node "$HERE/collect.js" "$HERE/brands.json" "$W/run"
python3 "$HERE/build.py" "$HERE/brands.json" "$W/run" "$W/site"
