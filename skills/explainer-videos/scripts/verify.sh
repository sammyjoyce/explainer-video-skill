#!/usr/bin/env bash
# Usage: verify.sh VIDEO.mp4 [RENDER.log] [TARGET_LUFS]
# Technical checks before delivery. Prints PASS or FAIL per check and exits 1 on any FAIL.
# Visual review is separate: run contact_sheet.sh and look at it.
set -uo pipefail
video="${1:?usage: verify.sh VIDEO.mp4 [RENDER.log] [TARGET_LUFS]}"
log="${2:-}"
target="${3:--16}"
fail=0
check() { if [ "$2" = ok ]; then echo "PASS  $1"; else echo "FAIL  $1"; fail=1; fi; }

echo "streams:"
ffprobe -v error -show_entries stream=codec_type,codec_name,width,height,r_frame_rate,duration -of csv=p=0 "$video" | sed 's/^/  /'

vcodec=$(ffprobe -v error -select_streams v:0 -show_entries stream=codec_name -of csv=p=0 "$video")
acodec=$(ffprobe -v error -select_streams a:0 -show_entries stream=codec_name -of csv=p=0 "$video")
check "video is h264 ($vcodec)" "$([ "$vcodec" = h264 ] && echo ok)"
check "audio is aac ($acodec)" "$([ "$acodec" = aac ] && echo ok)"

vdur=$(ffprobe -v error -select_streams v:0 -show_entries stream=duration -of csv=p=0 "$video")
adur=$(ffprobe -v error -select_streams a:0 -show_entries stream=duration -of csv=p=0 "$video")
drift=$(python3 -c "print(round(abs(float('${vdur:-0}') - float('${adur:-0}')), 2))")
check "audio and video durations within 1.5 s (diff ${drift} s)" "$(python3 -c "print('ok' if $drift <= 1.5 else '')")"

meter=$(ffmpeg -hide_banner -nostats -i "$video" -vn -af ebur128=peak=true -f null - 2>&1)
I=$(awk '/^ +I:/{v=$2} END{print v}' <<<"$meter")
P=$(awk '/^ +Peak:/{v=$2} END{print v}' <<<"$meter")
check "integrated loudness ${I} LUFS within 1 LU of ${target}" "$(python3 -c "print('ok' if abs($I - ($target)) <= 1 else '')")"
check "true peak ${P} dBTP at or below -1" "$(python3 -c "print('ok' if $P <= -1 else '')")"

if [ -n "$log" ]; then
  sync=$(grep -c '^SYNC' "$log" || true)
  check "no SYNC lines in $log (${sync})" "$([ "$sync" = 0 ] && echo ok)"
fi
exit $fail
