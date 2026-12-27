#!/usr/bin/env bash
# Usage: contact_sheet.sh VIDEO OUT.png [COLS] [ROWS]
# Samples COLS*ROWS evenly spaced frames into one grid image for a first-pass visual review.
# Tile k, counted from 0, shows the frame at k x duration / tiles, and the timestamp says the same.
# Timestamps are burned in when ffmpeg has the drawtext filter (Homebrew's ffmpeg-full does).
# Always write to a NEW filename per review round: image viewers can serve a stale image if the path is reused.
set -euo pipefail
video=$1 out=$2 cols=${3:-4} rows=${4:-3}
case "$out" in *.png|*.jpg|*.jpeg) ;; *) echo "contact_sheet: OUT must be a .png or .jpg, not $out" >&2; exit 2;; esac
if [ "$video" -ef "$out" ]; then echo "contact_sheet: $out is the input itself" >&2; exit 2; fi
mkdir -p "$(dirname "$out")"
n=$((cols * rows))
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$video")
stamp=""
filters=$(ffmpeg -hide_banner -filters 2>/dev/null)
if grep -q ' drawtext ' <<<"$filters"; then
  stamp="drawtext=text='%{pts\:hms}':x=8:y=8:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6,"
else
  echo "contact_sheet: ffmpeg has no drawtext filter, so frames carry no timestamps" >&2
fi
tmp=$(mktemp -d "$(dirname "$out")/.sheet.XXXXXX")   # beside the sheet, so that a failed run leaves the old one
trap 'rm -rf "$tmp"' EXIT
ffmpeg -v error -y -i "$video" -vf \
  "fps=${n}/${dur}:round=up,scale=640:-1,${stamp}tile=${cols}x${rows}:padding=4" \
  -frames:v 1 "$tmp/sheet.${out##*.}"
mv "$tmp/sheet.${out##*.}" "$out"
echo "$out"
