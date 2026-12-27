#!/usr/bin/env python3
"""Generate a music bed with ElevenLabs Music and loudness-match it to the narration.

Usage: music.py music.json [--out audio/music.mp3] [--target -23] [--redo] [--dry-run] [--paid]

music.json is the request body for POST /v1/music. Either a single prompt:
  {"model_id": "music_v2_5", "force_instrumental": true, "music_length_ms": 380000,
   "prompt": "Calm, curious ambient electronic bed for an explainer video: soft warm pads, gentle plucked
              arpeggios, slow tempo, minimal percussion, unobtrusive, sits under narration"}
or a composition plan with one chunk per chapter, so the score changes with the film (each chunk 3 to 120 s):
  {"model_id": "music_v2_5", "composition_plan": {"chunks": [
     {"text": "[Opening]\\n{soft pads fade in, a gentle curious felt piano motif}", "duration_ms": 30000,
      "positive_styles": ["soft ambient electronic documentary underscore", "70 BPM", "D major"],
      "negative_styles": ["vocals", "drums", "busy melody"], "context_adherence": "high"}]}}

Writes the generation to <out stem>.raw.mp3 (request and hash in <out stem>.gen.json) and <out>
normalised to --target LUFS on every run. Cached by a hash of the request body; --redo regenerates anyway.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import eleven
import loudness

MUSIC_PATH = "/v1/music?output_format=mp3_48000_192"
CHUNK_MS = (3000, 120000)


def check(body):
    for i, chunk in enumerate(body.get("composition_plan", {}).get("chunks", [])):
        ms = chunk.get("duration_ms", 0)
        if not CHUNK_MS[0] <= ms <= CHUNK_MS[1]:
            sys.exit(f"chunk {i} is {ms} ms; each chunk must be {CHUNK_MS[0]} to {CHUNK_MS[1]} ms")
    if "prompt" not in body and "composition_plan" not in body:
        sys.exit("music.json needs either a prompt or a composition_plan")


def length(body):
    chunks = body.get("composition_plan", {}).get("chunks", [])
    ms = sum(c["duration_ms"] for c in chunks) if chunks else body.get("music_length_ms")
    return f"{ms / 1000:.1f} seconds of music" if ms else "music of unknown length (set music_length_ms to know the cost)"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                 allow_abbrev=False)   # so that --paid is always written out
    ap.add_argument("request")
    ap.add_argument("--out", default="audio/music.mp3")
    ap.add_argument("--target", type=float, default=-23.0, help="LUFS; set it to your narration's loudness")
    ap.add_argument("--redo", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--paid", action="store_true", help="the user said yes to paid clips; without it nothing is bought")
    a = ap.parse_args(argv)

    body = json.loads(Path(a.request).read_text())
    check(body)
    out = Path(a.out)
    eleven.check_names([out.stem])
    if out.stem.lower().endswith(".raw"):
        sys.exit(f"{out.name} is the name of the raw take of {out.stem[:-4]}.mp3. Choose another --out.")
    raw, meta = out.with_suffix(".raw.mp3"), out.with_suffix(".gen.json")
    narration = out.parent / "timing.json"
    if narration.exists():
        eleven.check_score(out.stem, json.loads(narration.read_text()))
    tag = hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]
    fresh = raw.exists() and meta.exists() and json.loads(meta.read_text()).get("hash") == tag
    if a.dry_run:
        print(f"{'cached' if fresh and not a.redo else 'would generate'}: {length(body)}")
        return

    if a.redo or not fresh:
        eleven.need_yes(a.paid, length(body))
    out.parent.mkdir(parents=True, exist_ok=True)
    if a.redo or not fresh:
        score = eleven.request(MUSIC_PATH, eleven.api_key(), body, timeout=1200)
        meta.unlink(missing_ok=True)   # first, so that a break never pairs the new score with the old request
        raw.write_bytes(score)
        meta.write_text(json.dumps({"hash": tag, "request": body}, indent=1))
        print(f"generated {raw}")
    loudness.normalize(raw, out, a.target, sample_rate=48000)
    print(f"{out}: {loudness.duration(out):.1f}s at {a.target} LUFS")


if __name__ == "__main__":
    try:
        main()
    except eleven.ElevenLabsError as e:
        sys.exit(str(e))
