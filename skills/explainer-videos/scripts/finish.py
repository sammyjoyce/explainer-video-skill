#!/usr/bin/env python3
"""Turn a Manim render into the deliverable MP4.

Usage: finish.py RENDER.mp4 OUT.mp4 [--music music.mp3] [--music-db -11]

- Copies the video stream (no re-encode); audio becomes AAC 192k.
- With --music: bed is lowered, faded in/out, trimmed, and sidechain-ducked under the
  narration so it dips while someone is speaking. --music-db -11 suits a bed that music.py
  normalised to the narration's loudness. For a raw ElevenLabs bed, use about -22.
- If RENDER.srt exists (NarratedScene captions), it is muxed as a soft mov_text track
  and copied to OUT.srt. An OUT.srt that was corrected by hand stays as OUT.1.srt.
- OUT.mp4 and OUT.srt are replaced only after the new film is there and complete.
- Writes with +faststart so the file streams in browsers.
"""
import json, subprocess, sys
from pathlib import Path

import files


def probe(path):
    """The seconds of a film and the kinds of its streams."""
    seen = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", str(path)]))
    return float(seen["format"]["duration"]), {s["codec_type"] for s in seen["streams"]}


def main():
    a = sys.argv[1:]
    if len(a) < 2 or a[0] in ("-h", "--help"):
        sys.exit(__doc__)
    src, out = Path(a[0]), Path(a[1])
    music = Path(a[a.index("--music") + 1]) if "--music" in a else None
    db = float(a[a.index("--music-db") + 1]) if "--music-db" in a else -11
    for needed in filter(None, (src, music)):
        if not needed.exists():
            sys.exit(f"finish: there is no {needed}")
    if src.resolve() == out.resolve():
        sys.exit("finish: OUT.mp4 is the render itself. Give the finished film another name.")
    srt, out_srt = src.with_suffix(".srt"), out.with_suffix(".srt")
    dur, _ = probe(src)
    voice = f"[0:a]apad=whole_dur={dur:.3f}"   # Manim's sound ends with the last clip, and the picture may go on

    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(src)]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]
    if srt.exists():
        cmd += ["-i", str(srt)]
    if music:
        graph = (f"[1:a]volume={db}dB,atrim=0:{dur:.2f},afade=t=in:d=3,afade=t=out:st={max(dur - 5, 0):.2f}:d=5[m];"
                 f"{voice},asplit[v][sc];[m][sc]sidechaincompress=threshold=0.02:ratio=6:attack=20:release=400[md];"
                 "[v][md]amix=inputs=2:duration=first:normalize=0[a]")
    else:
        graph = f"{voice}[a]"
    cmd += ["-filter_complex", graph, "-map", "0:v", "-map", "[a]"]
    if srt.exists():
        cmd += ["-map", f"{2 if music else 1}:s", "-c:s", "mov_text", "-metadata:s:s:0", "language=eng"]
    cmd += ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]
    captions = srt.exists() and srt.resolve() != out_srt.resolve()
    with files.replacing(*([out, out_srt] if captions else [out])) as new:
        new, new_srt = new if captions else (new, None)
        subprocess.run([*cmd, str(new)], check=True)
        length, kinds = probe(new)
        if not {"video", "audio"} <= kinds or length < dur - 1:
            sys.exit(f"finish: the new film is incomplete ({length:.1f} of {dur:.1f} s, {', '.join(sorted(kinds))}), so {out} stays as it was")
        if captions:
            files.write(new_srt, srt.read_bytes())
            files.keep_changed(out_srt, new_srt)
    print(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,duration",
         "-of", "csv=p=0", str(out)], text=True))


if __name__ == "__main__":
    main()
