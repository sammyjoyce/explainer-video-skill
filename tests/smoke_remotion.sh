#!/usr/bin/env bash
# End-to-end Remotion smoke test with the free macOS scratch voice.
# Usage: tests/smoke_remotion.sh [WORKDIR]
set -euo pipefail
skill="$(cd "$(dirname "$0")/../skills/explainer-videos" && pwd)"
work="${1:-$(mktemp -d)}"
mkdir -p "$work" && cd "$work"
cp -R "$skill/assets/remotion/." .
cp "$skill/assets/script.json" .
export EXPLAINER_SKILL="$skill"

npm install --no-audit --no-fund --loglevel=error
npm run -s voice:scratch
npm run -s timeline
npm run -s typecheck
npm run -s render
npm run -s master
bash "$skill/scripts/contact_sheet.sh" out/film.mp4 out/sheet-1.png 4 3
npm run -s verify
echo "smoke_remotion: ok in $work"
