#!/usr/bin/env python3
"""Generate sound effects with ElevenLabs and loudness-match them to the narration.

Usage: sfx.py sfx.json [--out audio/sfx] [--target -23] [--redo a,b] [--dry-run] [--paid]

sfx.json:
  {"sounds": {
     "soft_whoosh": {"prompt": "Very soft airy whoosh, smooth and gentle, cinematic, no impact, no hiss",
                     "seconds": 1.2, "influence": 0.6},
     "room_tone":   {"prompt": "Quiet cafe room tone, distant murmur, soft air conditioning hum",
                     "seconds": 10, "influence": 0.4, "loop": true}}}

Writes <out>/raw/<name>.mp3 as generated, <out>/<name>.mp3 normalised to --target LUFS on every
run, and <out>/manifest.json {name: {seconds, loop}}. With every clip at the narration's loudness, a
placement level is simply dB relative to the voice. Each clip is cached by a hash of model,
prompt, seconds, influence and loop; --redo regenerates named clips. The clip it replaces stays as
<out>/raw/.takes/<name>.1.mp3 with its .json.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import eleven
import files
import loudness

MODEL = "eleven_text_to_sound_v2"
SFX_PATH = "/v1/sound-generation?output_format=mp3_44100_128"


def spec(sound):
    return {"prompt": sound["prompt"], "seconds": float(sound["seconds"]),
            "influence": float(sound.get("influence", 0.6)), "loop": bool(sound.get("loop", False))}


def sound_hash(s):
    return hashlib.sha1(f"{MODEL}|{s['prompt']}|{s['seconds']}|{s['influence']}|{s['loop']}".encode()).hexdigest()[:12]


def generate(key, s):
    body = {"text": s["prompt"], "model_id": MODEL, "duration_seconds": s["seconds"],
            "prompt_influence": s["influence"], "loop": s["loop"]}
    return eleven.request(SFX_PATH, key, body, timeout=180)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                 allow_abbrev=False)   # so that --paid is always written out
    ap.add_argument("manifest")
    ap.add_argument("--out", default="audio/sfx")
    ap.add_argument("--target", type=float, default=-23.0, help="LUFS; set it to your narration's loudness")
    ap.add_argument("--redo", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--paid", action="store_true", help="the user said yes to paid clips; without it nothing is bought")
    a = ap.parse_args(argv)

    sounds = {name: spec(s) for name, s in json.loads(Path(a.manifest).read_text())["sounds"].items()}
    eleven.check_names(sounds)
    redo = {k for k in a.redo.split(",") if k}
    if redo - set(sounds):
        sys.exit(f"--redo names unknown sounds: {', '.join(sorted(redo - set(sounds)))}")
    out, raw = Path(a.out), Path(a.out) / "raw"
    timing, scores = out / "timing.json", [p.name.removesuffix(".gen.json").lower() for p in out.glob("*.gen.json")]
    taken = {k.lower() for k in (json.loads(timing.read_text()) if timing.exists() else {})} | {n for s in scores for n in (s, f"{s}.raw")}
    if clash := [n for n in sounds if n.lower() in taken]:
        sys.exit(f"{out} holds a segment or a score named {', '.join(clash)}. Give the effects a folder of their own.")

    files.recover(raw)

    def cached(name):
        meta = raw / f"{name}.json"
        return (raw / f"{name}.mp3").exists() and meta.exists() and json.loads(meta.read_text()).get("hash") == sound_hash(sounds[name])

    todo = [n for n in sounds if n in redo or not cached(n)]
    if a.dry_run:
        for n in todo:
            print(f"would generate {n:>14}: {sounds[n]['seconds']:4.1f}s  {sounds[n]['prompt'][:60]}")
        print(f"{len(todo)} of {len(sounds)} sounds, {sum(sounds[n]['seconds'] for n in todo):.1f} seconds to generate")
        return

    if todo:
        eleven.need_yes(a.paid, f"{len(todo)} sound effects, {sum(sounds[n]['seconds'] for n in todo):.1f} seconds")
    raw.mkdir(parents=True, exist_ok=True)
    key = eleven.api_key() if todo else None
    manifest = {}
    for name, s in sounds.items():
        src, meta, dst = raw / f"{name}.mp3", raw / f"{name}.json", out / f"{name}.mp3"
        if name in todo:
            files.write_paid(src, meta, generate(key, s), {"hash": sound_hash(s), **s}, raw / ".takes")
            print(f"generated {name}", flush=True)
        loudness.normalize(src, dst, a.target)
        manifest[name] = {"seconds": round(loudness.duration(dst), 3), "loop": s["loop"]}
    with files.rebuilding(out / "manifest.json") as new:
        files.write(new, json.dumps(manifest, indent=1))
    print(f"{len(manifest)} sounds ready in {out}")


if __name__ == "__main__":
    try:
        main()
    except eleven.ElevenLabsError as e:
        sys.exit(str(e))
