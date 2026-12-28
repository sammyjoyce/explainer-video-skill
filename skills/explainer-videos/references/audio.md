# Audio for every pipeline

Every pipeline uses the same audio chain. Narrate, optionally add sound effects and a music bed, duck the music under the voice, master to -16 LUFS, verify.

Contents:

1. Shared plumbing and the level model
2. Voice
3. Sound effects
4. Music
5. Ducking, three ways
6. Mastering and loudness targets
7. Costs and time

## 1. Shared plumbing and the level model

- `eleven.py` makes every ElevenLabs call. It reads the key from `ELEVENLABS_API_KEY`, then `XI_API_KEY`, then `.env.local` or `.env` in the working directory. It never reads `ELEVEN_API_KEY`. It retries 429, 500, 502 and 503 with backoff.
- Each generator skips work it already paid for, but the three keep different things. `narrate.py` finds the latest take for each hash of text, voice, model and settings. Neighbouring text is not in the hash. `sfx.py` uses one raw clip per sound name, and `music.py` one raw take per output file. Both regenerate when the request changes, so going back to an older request pays again, unless you swap the old files back in. What a paid clip replaces is never deleted: it moves to `.takes/` under a number. Every generator has `--dry-run`.
- `python3 "$SKILL/scripts/loudness.py" FILE...` prints duration, integrated LUFS and true peak per file.

Sam's pipeline B set the level model. Normalise every sound effect and the music to the narration's loudness, so any placement level is "dB relative to the voice". `sfx.py` and `music.py` default to `--target -23`, Sam's figure for "≈ narration loudness". Measure your narration clips with `loudness.py audio/*.mp3` and pass their typical LUFS as `--target` if it differs.

## 2. Voice

### Model and voice

What Sam used:

| Use | Model | Voice | Settings |
|---|---|---|---|
| Manim films (default) | `eleven_multilingual_v2` ("most stable for long-form") | Premade "Brian" (deep narrator) | `stability 0.5`, `similarity_boost 0.75`, `mp3_44100_128`, neighbours sent as `previous_text`/`next_text` |
| Remotion film | `eleven_v4` | An Australian-accent narrator picked by label search, falling back to premade "Charlie" | `stability 0.5`, `similarity_boost 0.75`, `style 0.2`, `use_speaker_boost true`, then `atempo=1.15` |
| Product demo, long cut | `eleven_v4` | "Stuart", a male Australian voice from the ElevenLabs library | `stability 0.5`, `similarity_boost 0.75` |
| Psychopomp film | `eleven_v4` | "Archer" (calm British) | `stability 0.5`, `similarity 0.75`, `language en`, `seed 1117`, `[calm, warm, clear]` direction tag, `mp3_44100_192` |

Sam asks for v4 whenever he names a model. He gave no general verdict on v4 versus `eleven_multilingual_v2`. His skill says v2 is the most stable for long-form and v4 is more expressive. His voice prompts, verbatim:

> There should be an api key available now
> Use eleven_v4 to generate the voice

> Use an Australia (v4) voice this time

> use Archer (v4) for the voice when generating

`script.json` carries the choice. There is no default voice. `voice_id` falls back to `ELEVENLABS_VOICE_ID`.

```json
{"voice_id": "<voice id>", "model_id": "eleven_v4",
 "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "style": 0.2, "use_speaker_boost": true},
 "segments": {"intro1": "...", "intro2": "..."}}
```

Pick a voice from the account:

```sh
python3 "$SKILL/scripts/narrate.py" --list-voices                  # id, name, category, accent, gender, age, use case
python3 "$SKILL/scripts/narrate.py" --list-voices | grep -i austral
```

Pipeline B chose its voice the same way. It searched voice labels for "austral", preferred names or labels matching narrator, explainer or documentary, and fell back to the premade Charlie.

The skill has no tempo option. Pipeline B sped its takes with ffmpeg `atempo=1.15` and rescaled the word times to match. If you need that, apply it to the clips and scale the durations and word times in `timing.json` yourself.

### Write for the ear

- Spell out symbols ("five minute timeout", "proto"). Avoid parentheses and slashes.
- Write names phonetically if the voice mispronounces them. `narrate.py` speaks and captions the same text, so a respelling also shows in the captions. Pipeline B kept a `SPOKEN` table that rewrote numbers and dates for the voice only. The skill has no such table, so choose respellings that still read well, or fix the `.srt` afterwards. When `finish.py` runs again, it keeps your corrected file as `<film>.1.srt` and says so.
- Read the script aloud before generating.
- Keep segments to one to four sentences. Plan on about 150 spoken words per minute.
- Each cue word appears exactly once in its segment, so `at()` and `cue()` find the right one.
- Never read on-screen text verbatim. Show, then say.
- Freeze the wording before the paid take. Fact-check and approve the script first.

### Generate

```sh
python3 "$SKILL/scripts/narrate.py" script.json --out audio --provider say                   # free scratch take
python3 "$SKILL/scripts/narrate.py" script.json --out audio --provider say --say-voice Karen # en-AU, as pipeline B
python3 "$SKILL/scripts/narrate.py" script.json --out audio --dry-run                        # what would be billed
```

Tell the user what it lists and stop. Only after their yes to that:

```sh
python3 "$SKILL/scripts/narrate.py" script.json --out audio --paid                           # paid take, only after a yes from the user
```

A retake is bought again, so the user's yes has to cover it too:

```sh
python3 "$SKILL/scripts/narrate.py" script.json --out audio --redo intro2,core3 --paid       # re-take named segments
```

- **Scratch first.** Pipeline B rendered the whole film with macOS `say` (Karen, en-AU) before any paid voice, so Sam reviewed picture and pacing for free. `--provider say` speaks at 175 words per minute, trims silence at -50 dB from both ends, and spreads word times by character count. Cues are approximate, so re-check sync after the paid take.
- **Takes are kept.** `narrate.py` copies each take to `<out>/.takes/<key>.<hash>.mp3`, with a hash of text, voice, model and settings, and uses the latest take for each segment and hash. A renamed segment finds its take again. A clip that you changed by hand is copied there too before anything replaces it. Switching provider swaps every clip in `<out>`, and switching back restores the paid takes without a new charge. `--dry-run` shows which segments it would restore and which it would generate. Never delete `.takes/`.
- **Dry run.** `--dry-run` lists each segment it would generate with its character count, then the billable total (0 for `say`). Compare it with the plan's remaining characters. The webhooks worker froze its script when it saw only 4,754 characters left.
- **Redo.** `--redo k1,k2` regenerates named segments even when unchanged, for a take you don't like. Each redo is billed. If one stops halfway, repeat it only with the keys that it hasn't printed as `generated`. The earlier take stays as `.takes/<key>.<hash>.1.mp3` with its `.json`. To go back to it, swap the names of the two pairs, remove `<out>/<key>.mp3` and run `narrate.py` again, which restores it for free.
- **Stitching.** Each request sends the neighbouring segments as `previous_text` and `next_text` for natural prosody across clips. If a model rejects stitching, `narrate.py` retries without it. A neighbour's hash does not include the segment next to it, so editing one segment leaves its neighbours' audio alone. Redo a neighbour if the join sounds off.
- **Cache.** A segment is regenerated only when no kept take matches its text, provider, voice, model and settings, or when `--redo` names it.

Every ElevenLabs call uses `/with-timestamps`. It returns character timings, so you get word cues and correctly spelled captions with no speech-to-text pass. Output is `<out>/<key>.mp3` plus `<out>/timing.json`:

```json
{"intro1": {"duration": 7.31, "hash": "...", "text": "...",
            "words": [{"w": "First", "start": 0.12, "end": 0.41}]}}
```

Listen to the clips, or at least check the durations `narrate.py` prints, before animating. Durations come from `ffprobe`, never word counts.

## 3. Sound effects

`sfx.py` calls `eleven_text_to_sound_v2` at `/v1/sound-generation`. `sfx.json` lists the sounds. This is Sam's pipeline B soft palette, prompts verbatim:

```json
{"sounds": {
  "soft_whoosh": {"prompt": "Very soft airy whoosh, smooth and gentle, cinematic, no impact, no hiss", "seconds": 1.2, "influence": 0.6},
  "soft_tick":   {"prompt": "Delicate soft glassy UI tick, minimal, like a light tap on a glass, clean", "seconds": 0.5, "influence": 0.7},
  "soft_pluck":  {"prompt": "Gentle warm soft synth pluck, single note, ambient and minimal, soft attack", "seconds": 1.0, "influence": 0.6},
  "soft_swell":  {"prompt": "Soft ambient synth pad swell rising then fading, airy and cinematic, gentle", "seconds": 3.0, "influence": 0.5},
  "soft_thud":   {"prompt": "Soft muffled rounded low thud, gentle and minimal, no click", "seconds": 0.6, "influence": 0.6},
  "chime_final": {"prompt": "Gentle warm three note chime, uplifting, soft mallets", "seconds": 2.2, "influence": 0.5}
}}
```

First ask what it would buy:

```sh
python3 "$SKILL/scripts/sfx.py" sfx.json --out audio/sfx --dry-run          # Manim; use --out public/sfx for Remotion
```

Tell the user what it lists and stop. Only after their yes to that:

```sh
python3 "$SKILL/scripts/sfx.py" sfx.json --out audio/sfx --paid
python3 "$SKILL/scripts/sfx.py" sfx.json --out audio/sfx --target -21    # when the narration measures -21 LUFS
```

A retake is bought again, so the user's yes has to cover it too:

```sh
python3 "$SKILL/scripts/sfx.py" sfx.json --out audio/sfx --redo soft_tick --paid
```

It writes `raw/<name>.mp3` as generated (with its hash in `raw/<name>.json`), `<name>.mp3` normalised to `--target` LUFS with a -1 dBFS limiter, and `manifest.json` (`{name: {seconds, loop}}`). Raw ElevenLabs effects vary from -7 to -29 LUFS, which is why every clip is normalised. `sfx.py` uses one raw clip per sound name and regenerates it when the model, prompt, seconds, influence or loop change. The clip before it stays in `raw/.takes/` as `<name>.1.mp3` with its `.json`. Going back to an earlier prompt pays again, unless you swap the names of the two pairs. Every run re-normalises each clip from its raw file, which is local and free, so a new `--target` regenerates nothing. `--redo` takes sound names.

Prompts:

- Describe material and size, and end with exclusions ("No voice, no music.", "no impact, no hiss").
- One-shots use `influence` 0.45 to 0.7 and 0.5 to 4 s.
- Looping ambience beds (room tone, rain, wind) use `"loop": true`, `influence` 0.4 and 8 to 10 s.

Placement rules, Sam's `sfx.ts` header verbatim:

```ts
// Sound effects, curated to sit inside the score (Kurzgesagt-style: soft, sparse, under the voice). Each hit reuses the
// storyboard cue of the visual it accompanies, so it follows the narration timing (scripts/timeline.py).
// Clips: scripts/sfx.py → public/sfx/<name>.mp3, loudness-normalised to −23 LUFS ≈ the narration, so LEVEL_DB is simply
// "dB relative to the voice" — one number per sound. Tonal clips are tuned into the score's key by scripts/music.py.
// Rules: a list on screen ticks for every item or not at all · one accent per visual event · plucks only for key reveals ·
// whooshes only for real moves · <on-screen object> sounds only when it moves · on-screen objects keep their own sound.
```

Levels for the soft palette, in dB relative to the voice: `soft_tick -14`, `soft_pluck -22`, `soft_thud -15`, `soft_whoosh -17`, `soft_swell -17`, `chime_final -13`. In the final mix, accents sat a median 24 dB under the voice's peaks (21 to 26 dB for most of them) and never within 6 dB of the voice while it speaks.

The first SFX pass was too loud. Sam's request and his correction, verbatim:

> This is great! But it needs sound effects. see https://github.com/elevenlabs/skills/tree/main/sound-effects and include them in a new generated video and sebd to `<device>` again

> The sfx is far too loud... we are wanting the video to be like `<reference channel URL>`

The reference was Kurzgesagt. The agent moved effects from a median of 9.5 dB under the voice to 22.5 dB under, with fewer hits and lower beds. Start at the levels above, not louder.

Place each hit on the cue of the visual it accompanies:

```python
# Manim, inside a segment
self.at("arrow")
self.add_sound("audio/sfx/soft_whoosh.mp3", gain=-17)
self.play(GrowArrow(arrow))
```

```tsx
// Remotion, module level in src/Film.tsx (import segment and cue from "./timeline")
const SFX: [key: string, word: string, sound: string, db: number][] = [["core1", "arrow", "soft_whoosh", -17]];

// inside Film's <AbsoluteFill>
{SFX.map(([key, word, sound, db]) => (
  <Sequence key={`sfx-${key}-${word}`} from={segment(key).start + cue(key, word)}>
    <Audio src={staticFile(`sfx/${sound}.mp3`)} volume={Math.pow(10, db / 20)} />
  </Sequence>
))}
```

`cue()` returns the frame 6 frames before the word (0.2 s at 30 fps). The visual lands on that frame too, so the hit and the visual coincide. Sam's pipeline B stored hits as `[shot, cue, sound, trimDb?]`, for example `["1B", "1.02+8", "soft_tick"]`.

Sam's `music.py` also pitch-shifted tonal clips into the score's key. The skill does not. If a pluck or chime clashes with the score, regenerate it, or shift the normalised clip into a new file. This lowers `soft_pluck` by two semitones and keeps its length:

```sh
SEMITONES=-2
RATIO=$(python3 -c "print(2 ** ($SEMITONES / 12))")
ffmpeg -v error -y -i audio/sfx/soft_pluck.mp3 -af "asetrate=44100*$RATIO,aresample=44100,atempo=1/$RATIO" audio/sfx/soft_pluck_down2.mp3
python3 "$SKILL/scripts/loudness.py" audio/sfx/soft_pluck.mp3 audio/sfx/soft_pluck_down2.mp3
```

`sfx.py` writes its clips at 44.1 kHz, which is the `44100` in the filter. Write to a new name, because the next `sfx.py` run rebuilds `soft_pluck.mp3` from its raw take. On a 440 Hz test tone this command gave 391 Hz (392 expected), the same 1.00 s length, and a level 0.5 LU lower. If `loudness.py` shows the new clip more than about 1 LU off `--target`, move its placement level by the difference.

Pipeline D processes effects differently (trim to 3 ms before the onset, peak 0.5, 60 ms fade, -24 to -14 dB). See [psychopomp.md](psychopomp.md).

## 4. Music

`music.py` posts `music.json` as the request body to `/v1/music` and asks for `mp3_48000_192`. Sam used the `music_v2_5` model. Generate music last, once the timeline is frozen, because the length and chapter boundaries come from it.

Sam's request for the score, verbatim:

> Yes, do that now. See https://github.com/elevenlabs/skills/tree/main/music for more
>
> Have a plan before generating. We can reorder, and change levels of sfx etc. I want it to be polished, so the ambient music and sfx need to be tight and tidy

Write the mix plan (sections, styles, SFX levels, ducking) and get it approved before spending credits.

### Prompt mode

Use it for a single bed. Sam's codemode film used this prompt, verbatim, with `music_length_ms` 380000 (6:20 for a 6:14 film) and `force_instrumental: true`. Sam's record of that bed names no model, so this example uses pipeline B's.

```json
{"model_id": "music_v2_5", "force_instrumental": true, "music_length_ms": 380000,
 "prompt": "Calm, curious ambient electronic bed for a math-style explainer video: soft warm pads, gentle plucked arpeggios, slow tempo, minimal percussion, unobtrusive, sits under narration"}
```

### Composition plan mode

Give each chapter its own chunk, so the music changes with the film. Each chunk is 3 to 120 s (`music.py` exits otherwise). Split a longer chapter into two chunks. This is built from Sam's pipeline B constants. The first chunk carries all global styles plus its own. Later chunks carry their own styles plus the first four global ones. Every chunk carries the negative styles and `context_adherence: "high"`. Only the opening and end-card sections survive from Sam's plan, so the middle chunk is a placeholder.

```json
{"model_id": "music_v2_5", "composition_plan": {"chunks": [
  {"text": "[Opening]\n{soft pads fade in, a gentle curious felt piano motif}", "duration_ms": 32000,
   "positive_styles": ["soft ambient electronic documentary underscore", "warm analog synth pads", "gentle felt piano",
     "delicate celesta and soft mallet motifs", "curious, wondrous and calm", "slow and spacious with lots of air",
     "instrumental", "70 BPM", "D major", "wide stereo, polished production",
     "pads fade in from silence", "curious felt piano motif introduced softly"],
   "negative_styles": ["vocals", "singing", "choir", "spoken word", "drums", "heavy percussion", "busy melody", "aggressive", "distorted", "loud"],
   "context_adherence": "high"},
  {"text": "[<Chapter 2>]\n{<what the music does under this chapter>}", "duration_ms": 95000,
   "positive_styles": ["<local style>", "<local style>", "soft ambient electronic documentary underscore",
     "warm analog synth pads", "gentle felt piano", "delicate celesta and soft mallet motifs"],
   "negative_styles": ["vocals", "singing", "choir", "spoken word", "drums", "heavy percussion", "busy melody", "aggressive", "distorted", "loud"],
   "context_adherence": "high"},
  {"text": "[End cards]\n{a soft swell resolves to a warm final chord and fades to silence}", "duration_ms": 15000,
   "positive_styles": ["soft swell to a warm final chord", "gentle fade out ending", "soft ambient electronic documentary underscore",
     "warm analog synth pads", "gentle felt piano", "delicate celesta and soft mallet motifs"],
   "negative_styles": ["vocals", "singing", "choir", "spoken word", "drums", "heavy percussion", "busy melody", "aggressive", "distorted", "loud"],
   "context_adherence": "high"}
]}}
```

Set each `duration_ms` from the chapter's frames in `timeline.json` (Remotion) or the draft render's segment times (Manim). The chunks must sum to at least the video length.

### Generate

First ask what it would buy:

```sh
python3 "$SKILL/scripts/music.py" music.json --out audio/music.mp3 --dry-run     # cached, or seconds it would generate
```

Tell the user what it lists and stop. Only after their yes to that:

```sh
python3 "$SKILL/scripts/music.py" music.json --out audio/music.mp3 --paid
python3 "$SKILL/scripts/music.py" music.json --out audio/music.mp3 --target -21    # when the narration measures -21 LUFS
```

A retake is bought again, so the user's yes has to cover it too:

```sh
python3 "$SKILL/scripts/music.py" music.json --out audio/music.mp3 --redo --paid   # new take of the same request
```

It writes `music.raw.mp3`, `music.gen.json` (request and hash) and `music.mp3` normalised to `--target` LUFS at 48 kHz. It uses one raw take per output file and generates again when the request body changes. The score before it stays in `.takes/` beside it, as `music.raw.1.mp3` and `music.gen.1.json`. Going back to an earlier request pays again, unless you swap the two pairs. `--redo` takes no names. Every run rebuilds `music.mp3` from the raw take, so a new `--target` costs nothing. Use `--out public/audio/music.mp3` for Remotion.

Sam's `music.py` also ran ElevenLabs speech-to-text (`scribe_v2`) over the score to check for vocals, and detected its key. The skill does neither. Listen through the score for vocals before mixing, and check it with speech-to-text if anything sounds like words.

## 5. Ducking, three ways

| Pipeline | Method | Numbers |
|---|---|---|
| A, Manim (`finish.py`) | ffmpeg sidechain compression | Bed at -11 dB relative to the voice, 3 s fade in, 5 s fade out, `sidechaincompress=threshold=0.02:ratio=6:attack=20:release=400`, `amix normalize=0` |
| B, Remotion film (`duck.ts`) | Precomputed per-frame gain | -17 dB under speech, -11 dB in pauses of 45+ frames, -8 dB on end cards, 6-frame hold, 0.5 dB/frame fall that finishes before the line, 0.3 dB/frame rise |
| C, demo cut (`duckedVolume`) | Distance to nearest speech span | Gain 0.1 within 0.35 s of speech, 0.32 elsewhere, 0.6 s fade in, 2 s fade out |

Sam asked for a mix that was "polished" and "tight and tidy", and approved the agent's mix plan before generation. Measured on the stems, music sat 16.5 LU under narration and 11.7 LU under in pauses.

### A. `finish.py` sidechain (Manim)

```sh
python3 "$SKILL/scripts/finish.py" media/videos/scene/1080p60/Explainer.mp4 dns-explainer.mp4 --music audio/music.mp3
```

The filter graph it builds:

```text
[1:a]volume=-11dB,atrim=0:DUR,afade=t=in:d=3,afade=t=out:st=DUR-5:d=5[m];
[0:a]apad=whole_dur=DUR,asplit[v][sc];[m][sc]sidechaincompress=threshold=0.02:ratio=6:attack=20:release=400[md];
[v][md]amix=inputs=2:duration=first:normalize=0[a]
```

The bed loops (`-stream_loop -1`) if it is shorter than the render. `normalize=0` keeps the voice at full level. Sam's style guide target is a music mean about 14 dB below the narration. In his codemode film the raw bed measured -12.9 LUFS and the narration clips about -24 LUFS, so his `finish.py --music-db -22` put the bed about 11 dB under the voice before the sidechain duck. `music.py` normalises the bed to the narration's loudness, so the skill's `finish.py` defaults to `--music-db -11` for the same gap. For a raw bed that `music.py` did not make, measure both with `loudness.py` and set `finish.py --music-db` to (narration LUFS minus bed LUFS) minus 11. Then listen, and spot-check a speech window and a pause:

```sh
ffmpeg -ss 30 -t 10 -i dns-explainer.mp4 -vn -af volumedetect -f null - 2>&1 | grep -E "mean_volume|max_volume"
```

### B. `duck.ts` automation curve (Remotion)

`assets/remotion/src/duck.ts` keeps Sam's constants. The levels are `speech -17`, `pause -11` and `end -8` dB. `PAUSE` is 45 frames and `HOLD` 6 frames. `FALL` is 0.5 and `RISE` 0.3 dB per frame. It builds a target level per frame from the narration in `timeline.json`, bridges gaps shorter than `PAUSE` so the music doesn't pump, then slope-limits the curve. The backward pass makes each fall finish before the line starts. The forward pass makes rises lag. The skill's version takes each line from a segment's `voice` frame to its last word's end, and fades 30 frames in from and out to -60 dB where Sam's had a 40 dB drop in the last second.

To use it, set `MUSIC` in `src/Film.tsx` to the file under `public/` (for example `"audio/music.mp3"`). `Film.tsx` already passes `musicVolume` to the score's `<Audio volume={...}>`. `MUSIC_CURVE` exports the automation in dB for checking the mix. The levels assume the bed is normalised to the narration's loudness.

### C. `duckedVolume` (demo cut)

Sam's demo used a simpler curve, verbatim:

```tsx
/** Music volume that ducks within 0.35 s of any speech span and fades in and out. */
export const duckedVolume = (speech: (readonly [number, number])[], duration: number) => (f: number) => {
  const t = f / FPS;
  const near = Math.min(...speech.map(([s, e]) => (t < s ? s - t : t > e ? t - e : 0)));
  return interpolate(near, [0, 0.35], [0.1, 0.32], clamp) * interpolate(t, [0, 0.6, duration - 2, duration], [0, 1, 1, 0], clamp);
};
```

That is -20 dB near speech and about -10 dB elsewhere, with no slope limit. The skill ships no copy. Prefer `duck.ts` unless the cut is short and the bed light. The demo cut then took its loudness from `loudnorm` (section 6), not `master.sh`.

## 6. Mastering and loudness targets

`master.sh` is the skill's final loudness pass for every pipeline:

```sh
bash "$SKILL/scripts/master.sh" dns-explainer.mp4         # -16 LUFS, in place
bash "$SKILL/scripts/master.sh" dns-explainer.mp4 -14     # another target
```

It measures integrated loudness with `ebur128`, applies one static gain to reach the target, then limits at -2 dBFS (`alimiter=limit=0.794:attack=3:release=60`) with the audio resampled to 192 kHz around the limiter. Video and subtitle streams are copied. It avoids `loudnorm` on purpose, because loudnorm's dynamic mode can pump the score and undo the ducking. Sam's pipeline B master measured -16.3 LUFS and -1.7 dBTP.

The demo cut used single-pass `loudnorm` in its render script instead:

```sh
ffmpeg -v error -y -i out/raw.mp4 -c:v copy -af loudnorm=I=-16:TP=-1.5:LRA=11 -c:a aac -b:a 192k -movflags +faststart out/launch.mp4
```

| Where | Command | Target |
|---|---|---|
| Pipeline B master | `master.sh` (static gain from `ebur128`, then `alimiter=limit=0.794`) | -16 LUFS integrated. Measured -16.3 LUFS, -1.7 dBTP |
| Pipeline C and E | `loudnorm=I=-16:TP=-1.5:LRA=11` | -16 LUFS, -1.5 dBTP |
| Psychopomp per clip | `loudnorm=I=-16:TP=-1.5:LRA=11`, 48 kHz mono 160k, then mix with `alimiter=limit=0.95` | Delivered at -17.0 LUFS, -1.8 dBTP |
| Psychopomp QA gate | `qa-final.py` | Integrated -18 to -14 LUFS, true peak below -1 dBTP, duration within 0.5 s, Whisper word error at most 3%, caption timing misses at most 5% |
| Pipeline A, Sam's original | No loudness pass in `finish.py` | Sam's skill checked max volume below 0 dB and narration mean around -20 to -28 dB (`volumedetect`) |

Then verify:

```sh
bash "$SKILL/scripts/verify.sh" dns-explainer.mp4                         # Remotion, Psychopomp, recordings
bash "$SKILL/scripts/verify.sh" dns-explainer.mp4 review/render-hq.log    # Manim, also counts SYNC lines
```

A third argument sets a target other than -16 LUFS. It fails unless the video is h264, the audio is AAC, audio and video durations are within 1.5 s, integrated loudness is within 1 LU of the target (default -16), true peak is at or below -1 dBTP, and the render log (when given) has zero `^SYNC` lines. Quick meter on any file:

```sh
ffmpeg -hide_banner -nostats -i out.mp4 -vn -af ebur128=peak=true -f null - 2>&1 | grep -E "^ +(I|Peak):"
```

The balance check is also by ear. The music must be audibly lower under speech than in pauses, effects must never compete with words, and nothing may clip (`max_volume` below 0 dB).

## 7. Costs and time

| Video | Pipeline | Length | Elapsed | Sam's prompts | Measured cost |
|---|---|---|---|---|---|
| Codemode comparison | A | 6:14 | 32 min from prompt to final file | 1, plus 1 question | About $9 of model usage at list price (Amp estimate). 5,244 TTS characters |
| Zig builtins | A | 7:55 | 71 min | 1 | About $12. 6,854 characters |
| Webhooks | A | 2:49 | 9 h 8 min, including a four-model review and parallel chapter workers | 1 | About $46. 2,266 characters |
| Client explainer | A | 4:36 | 28 min to first render, revision about 2 h later | 2 | Not recorded |
| Illustrated film | B | 9:12 | About 4 h 24 min of production session, art and script revisions later | About 10 | Score alone 3,792 ElevenLabs credits, planned at about $1.40. Total not recorded |
| Product demo | C | 0:38 and 3:01 | About 6 h including a false start | About 13 | Not recorded |
| Editorial film | D | 5:47 | 2 h 8 min from go-ahead to delivery, after a crashed first attempt | 2 in the first run, 4 in the recovery | 5,610 credits in the run's locks (6,685 by the account counter). The agent estimated under US$2 |

The model-usage figures ($9, $12, $46) are Amp's list-price estimates for agent tokens. They are not ElevenLabs charges, and Sam's subscription costs are not included. Elapsed times are wall clock, not Sam's hands-on time.

Keep costs down:

- **Scratch voice first.** `narrate.py --provider say` costs nothing, but Apple allows it only in personal, non-commercial projects ([SKILL.md](../SKILL.md#setup)). Review picture and pacing on it.
- **Cache by hash.** Changing one segment regenerates one clip. Never delete `audio/`, a `raw/` folder or a `*.gen.json` file to "start clean".
- **Dry-run paid media.** `narrate.py --dry-run` prints billable characters. `sfx.py --dry-run` and `music.py --dry-run` print what they would generate. Pipeline D's plan mode estimated 4,317 characters before spending anything.
- **Freeze wording before voice.** Fact-check and approve the script first.
- **Short segments.** One to four sentences each, so a fix re-records seconds, not minutes.
- **Plan music once.** One composition plan for the whole film. `music.py` reuses the take until the request changes, and going back to an earlier plan pays again. Generate it after the timeline is final.
