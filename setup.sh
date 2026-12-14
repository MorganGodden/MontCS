#!/bin/sh
# One-time setup: Python packages, CS Demo Manager, and the web page. Safe to run again.
set -e
cd "$(dirname "$0")"
CSDM_VERSION=3.21.1

for tool in python3 node npm ffmpeg curl; do
  command -v "$tool" >/dev/null || { echo "Missing: $tool. Install it, then run this again." >&2; exit 1; }
done

[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

if [ ! -x vendor/csdm/csdm ]; then
  mkdir -p vendor && cd vendor
  curl -fLO "https://github.com/akiver/cs-demo-manager/releases/download/v$CSDM_VERSION/CS-Demo-Manager-$CSDM_VERSION.AppImage"
  chmod +x "CS-Demo-Manager-$CSDM_VERSION.AppImage" && "./CS-Demo-Manager-$CSDM_VERSION.AppImage" --appimage-extract >/dev/null
  rm -rf csdm && mv squashfs-root csdm && chmod +x csdm/csdm && rm "CS-Demo-Manager-$CSDM_VERSION.AppImage"
  cd ..
fi

(cd ui && npm ci && npm run build)
echo "Done. Start with: .venv/bin/python app.py  then open http://127.0.0.1:5730"
