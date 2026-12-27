#!/usr/bin/env bash
# Usage: master.sh VIDEO.mp4 [TARGET_LUFS]
# Final loudness pass, in place. Measures integrated loudness, applies one static gain to reach
# TARGET_LUFS (default -16), then a limiter at -2 dBFS. Video and subtitle streams are copied.
# A static gain keeps the music's ducking intact; loudnorm's dynamic mode can pump the score.
set -euo pipefail
in="${1:?usage: master.sh VIDEO.mp4 [TARGET_LUFS]}"
target="${2:--16}"
tmp=$(mktemp -d "$(dirname "$in")/.master.XXXXXX")   # beside the film, so that the last step is a rename
trap 'rm -rf "$tmp"' EXIT
out="$tmp/film.${in##*.}"
I=$(ffmpeg -hide_banner -nostats -i "$in" -vn -af ebur128 -f null - 2>&1 | awk '/^ +I:/{v=$2} END{print v}')
G=$(python3 -c "print(round($target - $I, 2))")
ffmpeg -y -loglevel error -i "$in" -map 0 -c copy \
  -af "aresample=192000,volume=${G}dB,alimiter=limit=0.794:attack=3:release=60:level=false,aresample=48000" \
  -c:a aac -b:a 192k -movflags +faststart "$out"
echo "master: input $I LUFS, gain ${G} dB"
ffmpeg -hide_banner -nostats -i "$out" -vn -af ebur128=peak=true -f null - 2>&1 | grep -E "^ +(I|Peak):"
mv "$out" "$in"   # last, so that a film that can't be measured replaces nothing
