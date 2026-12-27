#!/usr/bin/env python3
"""Duration and loudness helpers built on ffmpeg/ffprobe.

As a command, prints duration, integrated loudness and true peak for each file:
  loudness.py audio/intro1.mp3 audio/music.mp3
"""
import re
import subprocess
import sys

import files

SILENT_LUFS = -70.0


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def measure(path):
    """(integrated LUFS, true peak dBTP). Clips too short or quiet to gate report SILENT_LUFS."""
    log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", "ebur128=peak=true:framelog=quiet",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    lufs = re.findall(r"^ +I: +(-?[0-9.]+|-inf|nan) LUFS", log, re.M)
    peak = re.findall(r"^ +Peak: +(-?[0-9.]+|-inf) dBFS", log, re.M)
    integrated = float(lufs[-1]) if lufs and lufs[-1] not in ("-inf", "nan") else SILENT_LUFS
    return max(integrated, SILENT_LUFS), float(peak[-1]) if peak else float("-inf")


def normalize(src, dst, target=-23.0, sample_rate=44100):
    """Static gain to `target` LUFS with a -1 dBFS limiter."""
    lufs, _ = measure(src)
    gain = 0.0 if lufs <= SILENT_LUFS else target - lufs
    with files.rebuilding(dst) as new:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", f"volume={gain:.2f}dB,alimiter=limit=0.89:level=false",
                        "-ar", str(sample_rate), "-b:a", "192k", str(new)], check=True)
    return gain


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        sys.exit(__doc__)
    for path in sys.argv[1:]:
        lufs, peak = measure(path)
        print(f"{path}: {duration(path):7.2f}s  {lufs:6.1f} LUFS  {peak:5.1f} dBTP")


if __name__ == "__main__":
    main()
