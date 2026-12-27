#!/usr/bin/env python3
"""Generate per-segment narration with word timings.

Usage:
  narrate.py script.json [--out audio] [--provider elevenlabs|say] [--say-voice NAME] [--redo k1,k2] [--dry-run] [--paid]
  narrate.py --list-voices

script.json (segment order = video order):
  {"voice_id": "<voice id>", "model_id": "eleven_multilingual_v2",
   "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
   "segments": {"intro1": "First sentence ...", "intro2": "..."}}

voice_id falls back to ELEVENLABS_VOICE_ID when it is missing or a <placeholder>. Writes <out>/<key>.mp3 and <out>/timing.json:
  {"intro1": {"duration": 7.31, "hash": "...", "text": "...",
              "words": [{"w": "First", "start": 0.12, "end": 0.41}, ...]}, ...}

--provider elevenlabs (default) calls POST /v1/text-to-speech/{voice}/with-timestamps, so word
times come from the script text itself, with no speech-to-text pass. Neighbouring segments go
along as previous_text/next_text for natural prosody across clips.
--provider say makes a free macOS scratch take with word times spread by character count, for
timing a cut before paying for a voice.

Every take is also kept in <out>/.takes/<key>.<hash>.mp3, for its segment and a hash of text, voice, model and settings.
A segment is regenerated only when no take matches its current inputs, or when --redo names it
(for a take you don't like). Going back to a script, voice or provider you already generated
restores the earlier take for free. --dry-run lists what would be generated and the billable
characters without calling anything, and runs before a voice is chosen. The API key is read only when a clip must be made.
A paid clip is made only with --paid, and that needs the user's yes.
"""
import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import eleven
import loudness

DEFAULT_MODEL = "eleven_multilingual_v2"
DEFAULT_SETTINGS = {"stability": 0.5, "similarity_boost": 0.75}
TTS_PATH = "/v1/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128"
TRIM_SILENCE = ("silenceremove=start_periods=1:start_threshold=-50dB,areverse,"
                "silenceremove=start_periods=1:start_threshold=-50dB,areverse")


def words_from_alignment(al):
    """Group character timings into words (runs of non-whitespace)."""
    words, cur = [], None
    for ch, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            cur = None
            continue
        if cur is None:
            cur = {"w": "", "start": round(s, 3), "end": round(e, 3)}
            words.append(cur)
        cur["w"] += ch
        cur["end"] = round(e, 3)
    return words


def spread_words(text, dur):
    """Word times for a take with no alignment: each word gets time in proportion to its length."""
    tokens = text.split()
    total = sum(len(t) + 1 for t in tokens) or 1
    words, acc = [], 0
    for t in tokens:
        start = dur * acc / total
        acc += len(t) + 1
        words.append({"w": t, "start": round(start, 3), "end": round(dur * acc / total, 3)})
    return words


def segment_hash(text, voice, model, settings):
    return hashlib.sha256(json.dumps([text, voice, model, settings]).encode()).hexdigest()[:16]


def find_take(takes, name, tag):
    """The metadata of the segment's own take. Else one of the same text: from before a rename, or from before takes carried names."""
    for meta in (takes / f"{name}.{tag}.json", takes / f"{tag}.json", *sorted(takes.glob(f"*.{tag}.json"))):
        if meta.exists() and meta.with_suffix(".mp3").exists():
            return meta


def store_take(mp3, meta, entry):
    """The metadata goes first and comes last, so that a break in between never pairs new audio with old times."""
    meta.unlink(missing_ok=True)
    shutil.move(mp3, meta.with_suffix(".mp3"))
    meta.write_text(json.dumps(entry))


def keep_live_takes(out, takes, old):
    """Older versions kept one take for all segments with the same text. So each clip in use gets a take of its own before anything is replaced."""
    for name, entry in old.items():
        meta = takes / f"{name}.{entry.get('hash')}.json"
        if "/" not in name and (out / f"{name}.mp3").exists() and not meta.exists():
            shutil.copyfile(out / f"{name}.mp3", meta.with_suffix(".mp3"))
            meta.write_text(json.dumps(entry))


def eleven_take(key, voice, model, settings, text, prev, nxt, mp3):
    body = {"text": text, "model_id": model, "voice_settings": settings}
    stitched = {**body, **({"previous_text": prev} if prev else {}), **({"next_text": nxt} if nxt else {})}
    path = TTS_PATH.format(voice=voice)
    try:
        res = json.loads(eleven.request(path, key, stitched))
    except eleven.ElevenLabsError as e:
        if "previous_text" not in e.detail and "next_text" not in e.detail:
            raise
        res = json.loads(eleven.request(path, key, body))
    mp3.write_bytes(base64.b64decode(res["audio_base64"]))
    return words_from_alignment(res.get("alignment") or res["normalized_alignment"])


def say_take(text, voice, mp3):
    with tempfile.TemporaryDirectory() as tmp:
        aiff = Path(tmp) / "take.aiff"
        subprocess.run(["say", "-r", "175", "-o", str(aiff), *(["-v", voice] if voice else []), text], check=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(aiff), "-af", TRIM_SILENCE,
                        "-ar", "44100", "-b:a", "128k", str(mp3)], check=True)
    return spread_words(text, loudness.duration(mp3))


def list_voices():
    voices = json.loads(eleven.request("/v1/voices", eleven.api_key()))["voices"]
    for v in sorted(voices, key=lambda v: v.get("name", "")):
        labels = v.get("labels") or {}
        tags = ", ".join(str(labels[k]) for k in ("accent", "gender", "age", "use_case", "descriptive") if labels.get(k))
        print(f"{v['voice_id']}  {v.get('name', '?'):<28} {v.get('category', ''):<12} {tags}")


def parse_args(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                 allow_abbrev=False)   # so that --paid is always written out
    ap.add_argument("script", nargs="?")
    ap.add_argument("--out", default="audio")
    ap.add_argument("--provider", choices=["elevenlabs", "say"], default="elevenlabs")
    ap.add_argument("--say-voice", default=None, help="macOS voice for --provider say, e.g. Samantha or Karen")
    ap.add_argument("--redo", default="", help="comma-separated segment keys to regenerate")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--paid", action="store_true", help="the user said yes to paid clips; without it nothing is bought")
    ap.add_argument("--list-voices", action="store_true")
    a = ap.parse_args(argv)
    if not a.list_voices and not a.script:
        ap.error("script.json is required")
    return a


def main(argv=None):
    a = parse_args(argv)
    if a.list_voices:
        return list_voices()

    script = json.loads(Path(a.script).read_text())
    segs = list(script["segments"].items())
    keys = [k for k, _ in segs]
    eleven.check_names(keys)
    for meta in Path(a.out).glob("*.gen.json"):   # what music.py leaves beside a score. It looks for segments in turn.
        eleven.check_score(meta.name.removesuffix(".gen.json"), keys)
    if a.provider == "elevenlabs":
        voice = script.get("voice_id", "")
        if not voice or voice.startswith("<"):
            voice = os.environ.get("ELEVENLABS_VOICE_ID", "")
        if not voice and not a.dry_run:
            sys.exit("Set voice_id in script.json or ELEVENLABS_VOICE_ID (see: narrate.py --list-voices).")
        model = script.get("model_id", DEFAULT_MODEL)
        settings = script.get("voice_settings", DEFAULT_SETTINGS)
    else:
        if not shutil.which("say"):
            sys.exit("--provider say needs the macOS `say` command.")
        voice, model, settings = a.say_voice, "say", None

    redo = {k for k in a.redo.split(",") if k}
    if redo - set(keys):
        sys.exit(f"--redo names unknown segments: {', '.join(sorted(redo - set(keys)))}")

    out = Path(a.out)
    timing_path = out / "timing.json"
    old = json.loads(timing_path.read_text()) if timing_path.exists() else {}
    hashes = {k: segment_hash(t, voice, model, settings) for k, t in segs}
    takes = out / ".takes"
    todo = [k for k in keys if k in redo or not (out / f"{k}.mp3").exists() or old.get(k, {}).get("hash") != hashes[k]]
    fresh = [k for k in todo if k in redo or not find_take(takes, k, hashes[k])]

    texts = dict(segs)
    billable = sum(len(texts[k]) for k in fresh) if a.provider == "elevenlabs" else 0
    if a.dry_run:
        for k in todo:
            print(f"{'would generate' if k in fresh else 'would restore':>14} {k:>12}: {len(texts[k]):5d} chars")
        print(f"{len(fresh)} of {len(keys)} segments to generate, {billable} billable characters")
        if a.provider == "elevenlabs" and not voice:
            print("no voice set yet, so every segment counts as new")
        return

    if fresh and a.provider == "elevenlabs":
        eleven.need_yes(a.paid, f"{billable} characters of voice")
    takes.mkdir(parents=True, exist_ok=True)
    keep_live_takes(out, takes, old)
    key = eleven.api_key() if fresh and a.provider == "elevenlabs" else None
    timing = {k: old[k] for k in keys if k in old and k not in todo}

    def save():
        timing_path.write_text(json.dumps({k: timing[k] for k in keys if k in timing}, indent=1))

    for i, (name, text) in enumerate(segs):
        if name not in todo:
            continue
        mp3 = out / f"{name}.mp3"
        if name in fresh:
            new = takes / ".new.mp3"
            if a.provider == "elevenlabs":
                prev = segs[i - 1][1] if i > 0 else ""
                nxt = segs[i + 1][1] if i + 1 < len(segs) else ""
                words = eleven_take(key, voice, model, settings, text, prev, nxt, new)
            else:
                words = say_take(text, voice, new)
            store_take(new, takes / f"{name}.{hashes[name]}.json", {"hash": hashes[name], "text": text, "words": words})
        take = find_take(takes, name, hashes[name])
        entry = {"duration": round(loudness.duration(take.with_suffix(".mp3")), 3), **json.loads(take.read_text())}
        save()   # without this segment, until its new clip is in place
        shutil.copyfile(take.with_suffix(".mp3"), mp3)
        timing[name] = entry
        save()
        print(f"{'generated' if name in fresh else 'restored'} {name}")
    save()

    dropped = [k for k in old if k not in keys]
    if dropped:
        print(f"dropped from timing.json (mp3 files left in place): {', '.join(dropped)}")
    for name in keys:
        t = timing[name]
        print(f"{name:>12}: {t['duration']:6.2f}s  {len(t['words'])} words")
    print(f"{'total':>12}: {sum(timing[k]['duration'] for k in keys):6.1f}s")


if __name__ == "__main__":
    try:
        main()
    except eleven.ElevenLabsError as e:
        sys.exit(str(e))
