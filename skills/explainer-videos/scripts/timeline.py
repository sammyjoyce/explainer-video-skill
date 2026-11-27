#!/usr/bin/env python3
"""Lay narration segments on a frame timeline for Remotion (or any frame-based renderer).

Usage:
  timeline.py script.json --timing public/audio/timing.json [--public public] [--out src/timeline.json]
              [--fps 30] [--lead 0.25] [--tail 0.45] [--outro 3.0] [--hold key=seconds ...]

Each segment gets `start` (its scene begins), `voice` (its clip begins, start + lead) and `end`
(voice + clip + tail + any --hold). The next segment starts where the previous one ends, and the
film ends --outro seconds after the last segment. Words keep frame times so scenes can cue on them.

Writes:
  {"fps": 30, "total": 1234,
   "segments": [{"key": "intro1", "start": 0, "voice": 8, "end": 230, "audio": "audio/intro1.mp3",
                 "words": [["First", 12, 20], ...]}, ...],
   "captions": [[from, to, "First line of caption"], ...]}

`audio` is relative to --public, ready for Remotion's staticFile(). Captions break at 42
characters or at . ? ! ; : like narrated.py's. Fails if timing.json lacks a segment, its text
differs from script.json, or its MP3 is missing, which means narrate.py has not been re-run.
It cannot see a voice or settings change with unchanged text. Re-run narrate.py after one.
"""
import argparse
import json
import os
import sys
from pathlib import Path

CAPTION_CHARS = 42
CAPTION_TAIL = 0.15


def caption_lines(words):
    lines, line = [], []
    for i, w in enumerate(words):
        line.append(w)
        text = " ".join(x["w"] for x in line)
        last = i == len(words) - 1
        nxt = len(text) + 1 + len(words[i + 1]["w"]) if not last else 0
        if last or nxt > CAPTION_CHARS or text[-1] in ".?!;:":
            lines.append(line)
            line = []
    return lines


def build(script, timing, audio_dir, fps, lead, tail, outro, holds):
    f = lambda s: round(s * fps)
    segments, captions, clock = [], [], 0.0
    for key, text in script["segments"].items():
        t = timing.get(key)
        if t is None or t["text"] != text:
            sys.exit(f"timing.json is stale for {key!r}; run narrate.py first")
        voice = clock + lead
        end = voice + t["duration"] + tail + holds.get(key, 0.0)
        segments.append({"key": key, "start": f(clock), "voice": f(voice), "end": f(end), "audio": f"{audio_dir}/{key}.mp3",
                         "words": [[w["w"], f(voice + w["start"]), f(voice + w["end"])] for w in t["words"]]})
        for line in caption_lines(t["words"]):
            captions.append([f(voice + line[0]["start"]), f(voice + line[-1]["end"] + CAPTION_TAIL), " ".join(w["w"] for w in line)])
        clock = end
    for cap, nxt in zip(captions, captions[1:]):
        cap[1] = min(cap[1], nxt[0])
    return {"fps": fps, "total": f(clock + outro), "segments": segments, "captions": captions}


def parse_holds(items):
    holds = {}
    for item in items:
        key, _, seconds = item.partition("=")
        holds[key] = float(seconds)
    return holds


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("--timing", default="public/audio/timing.json")
    ap.add_argument("--public", default="public")
    ap.add_argument("--out", default="src/timeline.json")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--lead", type=float, default=0.25)
    ap.add_argument("--tail", type=float, default=0.45)
    ap.add_argument("--outro", type=float, default=3.0)
    ap.add_argument("--hold", action="append", default=[], help="key=seconds of extra hold after a segment")
    a = ap.parse_args(argv)

    script = json.loads(Path(a.script).read_text())
    holds = parse_holds(a.hold)
    unknown = set(holds) - set(script["segments"])
    if unknown:
        sys.exit(f"--hold names unknown segments: {', '.join(sorted(unknown))}")
    timing_path = Path(a.timing)
    audio_dir = Path(os.path.relpath(timing_path.parent, a.public)).as_posix()
    missing = [k for k in script["segments"] if not (timing_path.parent / f"{k}.mp3").exists()]
    if missing:
        sys.exit(f"no MP3 in {timing_path.parent} for {', '.join(missing)}; run narrate.py first")
    tl = build(script, json.loads(timing_path.read_text()), audio_dir, a.fps, a.lead, a.tail, a.outro, holds)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(tl, ensure_ascii=False))
    print(f"timeline: {tl['total']} frames ({tl['total'] / a.fps:.1f} s), {len(tl['segments'])} segments, {len(tl['captions'])} captions -> {a.out}")


if __name__ == "__main__":
    main()
