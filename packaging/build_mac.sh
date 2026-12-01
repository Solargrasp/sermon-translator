#!/usr/bin/env bash
# Build "Sermon Translator.app" and a .dmg on an Apple Silicon Mac.
# Usage:  ./packaging/build_mac.sh
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m venv .venv-build
source .venv-build/bin/activate
pip install --upgrade pip
pip install ".[dev]"

pyinstaller packaging/sermon_translator.spec --noconfirm --clean

# Check the packaged app can load all its components.
"dist/Sermon Translator.app/Contents/MacOS/SermonTranslator" --self-test

# Optional code signing: export CODESIGN_ID="Developer ID Application: Your Church (TEAMID)"
if [[ -n "${CODESIGN_ID:-}" ]]; then
  codesign --deep --force --options runtime --sign "$CODESIGN_ID" "dist/Sermon Translator.app"
fi

hdiutil create -volname "Sermon Translator" -srcfolder "dist/Sermon Translator.app" \
  -ov -format UDZO "dist/SermonTranslator-mac.dmg"
echo "Built dist/SermonTranslator-mac.dmg (version $(python3 packaging/version.py))"
