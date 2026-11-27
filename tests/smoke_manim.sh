#!/usr/bin/env bash
# End-to-end Manim smoke test with the free macOS scratch voice.
# Usage: tests/smoke_manim.sh [WORKDIR]   (MANIM=/path/to/manim to override)
set -euo pipefail
skill="$(cd "$(dirname "$0")/../skills/explainer-videos" && pwd)"
manim="${MANIM:-manim}"
work="${1:-$(mktemp -d)}"
mkdir -p "$work/review" && cd "$work"
cp "$skill/assets/script.json" "$skill/assets/manim/scene.py" "$skill/scripts/narrated.py" .

python3 "$skill/scripts/narrate.py" script.json --out audio --provider say
"$manim" -ql --disable_caching scene.py Explainer 2>&1 | tee review/render.log >/dev/null
render=media/videos/scene/480p15/Explainer.mp4
test -f "$render" && test -f "${render%.mp4}.srt"
python3 "$skill/scripts/finish.py" "$render" explainer.mp4
bash "$skill/scripts/master.sh" explainer.mp4
bash "$skill/scripts/contact_sheet.sh" explainer.mp4 review/sheet-1.png 4 3
bash "$skill/scripts/verify.sh" explainer.mp4 review/render.log
echo "smoke_manim: ok in $work"
