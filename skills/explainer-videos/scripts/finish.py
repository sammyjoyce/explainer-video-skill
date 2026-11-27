#!/usr/bin/env python3
"""Turn a Manim render into the deliverable MP4.

Usage: finish.py RENDER.mp4 OUT.mp4 [--music music.mp3] [--music-db -11]

- Copies the video stream (no re-encode); audio becomes AAC 192k.
- With --music: bed is lowered, faded in/out, trimmed, and sidechain-ducked under the
  narration so it dips while someone is speaking. --music-db -11 suits a bed that music.py
  normalised to the narration's loudness. For a raw ElevenLabs bed, use about -22.
- If RENDER.srt exists (NarratedScene captions), it is muxed as a soft mov_text track
  and copied to OUT.srt.
- Writes with +faststart so the file streams in browsers.
"""
import shutil, subprocess, sys
from pathlib import Path


def main():
    a = sys.argv[1:]
    if len(a) < 2 or a[0] in ("-h", "--help"):
        sys.exit(__doc__)
    src, out = Path(a[0]), Path(a[1])
    music = Path(a[a.index("--music") + 1]) if "--music" in a else None
    db = float(a[a.index("--music-db") + 1]) if "--music-db" in a else -11
    srt = src.with_suffix(".srt")
    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)]))

    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(src)]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]
    if srt.exists():
        cmd += ["-i", str(srt)]
    if music:
        cmd += ["-filter_complex",
                f"[1:a]volume={db}dB,atrim=0:{dur:.2f},afade=t=in:d=3,afade=t=out:st={max(dur - 5, 0):.2f}:d=5[m];"
                "[0:a]asplit[v][sc];[m][sc]sidechaincompress=threshold=0.02:ratio=6:attack=20:release=400[md];"
                "[v][md]amix=inputs=2:duration=first:normalize=0[a]",
                "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v", "-map", "0:a"]
    if srt.exists():
        cmd += ["-map", f"{2 if music else 1}:s", "-c:s", "mov_text", "-metadata:s:s:0", "language=eng"]
        shutil.copy(srt, out.with_suffix(".srt"))
    cmd += ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    print(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,duration",
         "-of", "csv=p=0", str(out)], text=True))


if __name__ == "__main__":
    main()
