---
name: explainer-videos
description: "Produces narrated explainer videos: script, storyboard, ElevenLabs voice, animation timed to the words, sound, captions, MP4. Use for an explainer, animated walkthrough, 3Blue1Brown-style film, product demo, launch film or tightening a recording."
compatibility: "Needs ffmpeg and ffprobe, Python 3, and ELEVENLABS_API_KEY for paid audio. Pipelines add Manim Community Edition, Node.js for Remotion, or Rust for Psychopomp."
---

# Explainer videos

Narration first. Picture timed to the spoken words. A verified MP4 at the end.

## Contents

- [Pick the pipeline](#pick-the-pipeline)
- [Rules for every pipeline](#rules-for-every-pipeline)
- [Setup](#setup)
- [Pipeline A. Manim](#pipeline-a-manim)
- [Pipelines B and C. Remotion](#pipelines-b-and-c-remotion)
- [Scripts](#scripts)
- [Data shapes](#data-shapes)
- [Audio levels](#audio-levels)
- [Deliver](#deliver)
- [References](#references)

## Pick the pipeline

**First settle what kind of video it is.** A request that names an app or a product can mean two different films: an explainer of how it works, or a demo that shows it off.

- **It only names an app or one of its features** ("a video about X"): ask "Should this explain how it works, or show it off as a product demo?" and end your turn there. Wait for the answer before you write a brief or a script, or capture anything. Don't choose for the user and announce it. An agent once built a mechanism explainer when a promo was wanted.
- **Every other request:** go on without asking. That includes one that says which kind it wants ("how X works", "a launch video for X"), one about a concept, a protocol or an algorithm, and one about an existing film.

Then route by the request. Read the pipeline's reference before writing any code.

| The request | Pipeline | Reference |
|---|---|---|
| Explain a concept, protocol, codebase or comparison with diagrams | **A. Manim**, 3Blue1Brown style | [manim.md](references/manim.md), [manim-style.md](references/manim-style.md) |
| A polished illustrated film with sound design and a score, often from a supplied script | **B. Remotion film** | [remotion-film.md](references/remotion-film.md) |
| A product launch or demo of a real app | **C. Remotion over Playwright captures** | [remotion-demo.md](references/remotion-demo.md) |
| A crafted motion-graphics piece with 60 fps motion blur | **D. Psychopomp** (Rust) | [psychopomp.md](references/psychopomp.md) |
| Cut, tighten or package an existing recording | **E. video-edit-cli** | [recordings.md](references/recordings.md) |

Pipeline A is the default for explainers. Once the kind is settled, it runs from a one-line prompt to a finished film and is the cheapest. It stops only once, before the first paid clip, and not even there when the request already allows paid voice. Pipelines B, C and D stop at approval gates. [stages.md](references/stages.md) lists the gates and Sam's prompts for each stage.

## Rules for every pipeline

1. **Brief before build.** Write `brief.md` first: audience and prerequisites, the one question the video answers, the misconception to dislodge, the central visual metaphor, the "aha" moment, and target length at about 150 spoken words a minute. In B, C and D, show the brief and wait for approval before building. In A, keep going unless the user asked to see it.
2. **Every claim traces to a source you read.** For code topics, read the source, not only the README. Sparse-clone repos into `src/`. Fact-check the script before any paid voice.
3. **Invent nothing.** No made-up product names, URLs, people, numbers or UI. No "demo data" or "prototype" labels on screen. If something does not exist yet, say so in the brief and ask.
4. **The key lives in the environment.** Run `preflight.sh` before any paid step. Never print, guess or echo the key, and never paste it into a prompt or file. The scripts read `ELEVENLABS_API_KEY`, not `ELEVEN_API_KEY`. If the key is missing, tell the user before any paid step. The free scratch voice still works. Never mix voiced and silent segments in a delivered film.
5. **Ask before you spend, then spend once.** This holds in every pipeline, A included. Before the first paid clip, tell the user what it buys (the billable characters from `--dry-run`, the seconds of effects and music) and wait for a yes. A request that already allows it, such as "use my ElevenLabs key", is that yes. A key in the environment or in `.env` is not, and approval of a script or a cut isn't either. `narrate.py`, `sfx.py` and `music.py` buy nothing without `--paid`. Add it only after the yes. Pipeline D buys through its own program, where a plain `cargo run` of the film spends money: write `PSYCHOPOMP_MEDIA=plan` in front of it, and `apply` only after the yes. A yes covers what you named, not later changes or retakes. Get as far as you can for free first: with macOS `say`, a whole draft film on the scratch voice, otherwise the frozen script. Freeze the script wording before paid voice. Run every paid script with `--dry-run` first and report the characters or seconds. Every script caches by a hash of its inputs. Regenerate a take with `--redo` (`narrate.py` and `sfx.py` take keys, `music.py` takes none), never by deleting caches or lock files. When a `--redo` with several keys stops halfway, name only the keys that it hasn't printed as `generated` the next time, because the others would be bought again.
6. **Plan the mix before generating audio.** Decide which sounds, where, and at what level relative to the voice before calling `sfx.py` or `music.py`. A reference video for the sound design helps. First-pass effects were "far too loud" when this was skipped.
7. **Look at what you render.** A render that finishes proves the code runs, not that it looks right. Review every draft with `contact_sheet.sh` and full-size frames, using a new filename each round. [review.md](references/review.md) has the per-frame checklist.
8. **Small requests stay small.** When the user asks for one change, change only that. Sam's phrase for this is "not the content, just that".
9. **Long runs keep a decision log.** Append `ts, phase, decision, why, evidence, result` rows to `decisions.tsv` so another agent can pick up a crashed run.

## Setup

`$SKILL` below means the folder holding this file, for example `~/.claude/skills/explainer-videos`. Scripts run in place from `$SKILL/scripts`. They need only Python 3's standard library, ffmpeg and ffprobe.

```sh
SKILL=~/.claude/skills/explainer-videos
bash "$SKILL/scripts/preflight.sh" manim      # or remotion, psychopomp, all
```

`preflight.sh` checks ffmpeg filters (`loudnorm`, `ebur128`, `sidechaincompress`, `alimiter`, `drawtext`), libx264, the ElevenLabs key without printing it, macOS `say`, fonts, and the pipeline's toolchain. Fix every FAIL before starting. A missing key is a WARN, because the scratch voice needs none.

- **ffmpeg.** Homebrew's `ffmpeg-full` has `drawtext` (contact-sheet timestamps) and libass. It is keg-only, so put `$(brew --prefix ffmpeg-full)/bin` first on `PATH`. Plain `ffmpeg` works without timestamps.
- **Manim.** On macOS, `brew install cairo pango pkg-config`, then `uv tool install manim` and `uv tool update-shell`. On NixOS, `pip install manim` fails building pycairo, so use `nix build nixpkgs#manim`.
- **Remotion.** Node.js with npm. The starter pins `remotion` and `@remotion/cli` 4.0.538. Remotion has a licence of its own. It is free for individuals, non-profits and companies with up to 3 employees, also for commercial films. Larger companies need a paid one ([terms](https://www.remotion.dev/license), read for 4.0.538). If the film is for such a company, tell the user before you start.
- **Voice.** `python3 "$SKILL/scripts/narrate.py" --list-voices` lists the voices on the account. Put the chosen ID in `script.json` or `ELEVENLABS_VOICE_ID`. There is no default voice. Apple allows the free macOS voice only in personal, non-commercial projects, and forbids publishing it ([macOS licence, 2F](https://www.apple.com/legal/sla/docs/macOSTahoe.pdf)). That covers drafts too, so when a film is for a company, an organisation or the public, tell the user before you draft on it. ElevenLabs allows commercial use only on a paid plan ([terms](https://elevenlabs.io/terms-of-use)).

## Pipeline A. Manim

One `NarratedScene` per video. `say(key)` starts a clip. `at(word)` waits until 0.2 s before a spoken word. `remaining()` is the time left in the clip plus 0.35 s of padding, and `done()` holds until then. Read [manim.md](references/manim.md) for the full workflow and [manim-style.md](references/manim-style.md) before the first scene.

Set up the project and write `brief.md`, `storyboard.md` and the real segments in `script.json`:

```sh
mkdir dns-explainer && cd dns-explainer && mkdir review &&
cp "$SKILL/assets/script.json" "$SKILL/assets/manim/scene.py" "$SKILL/scripts/narrated.py" . &&
python3 "$SKILL/scripts/narrate.py" script.json --out audio --dry-run
```

The block stops when the folder is already there, so nothing in it is replaced. The last line names the billable characters and needs no key or voice.

Draft on the free scratch voice and review the whole film with it. Without macOS `say` there is none, so freeze the script, get the yes to paid voice now, and run the paid step below in place of the first line:

```sh
python3 "$SKILL/scripts/narrate.py" script.json --out audio --provider say
manim -ql --disable_caching scene.py Explainer > review/render.log 2>&1 || { tail -30 review/render.log; false; } &&
! grep '^SYNC' review/render.log &&
bash "$SKILL/scripts/contact_sheet.sh" media/videos/scene/480p15/Explainer.mp4 review/sheet-1.png 5 4
```

The `!` line stops the block and prints every cue that comes late. Fix those first.

The paid step, once the draft passes review and paid voice is allowed (rule 5). `script.json` starts with a placeholder for the voice, so choose one first. The cue words move with the new voice, so the `-ql` render and the SYNC check above come once more. If the user wants no paid voice, leave this step out and finish on the scratch take and tell them that Apple allows its voice only in personal, non-commercial films that aren't published ([Setup](#setup)):

```sh
python3 "$SKILL/scripts/narrate.py" --list-voices
python3 "$SKILL/scripts/narrate.py" script.json --out audio --dry-run
```

Let the user choose the voice, put its ID in `script.json` as `voice_id`, and tell them what the dry run lists. Only after their yes to both:

```sh
python3 "$SKILL/scripts/narrate.py" script.json --out audio --paid
```

Then render and finish:

```sh
manim -qh --disable_caching scene.py Explainer > review/render-hq.log 2>&1 || { tail -30 review/render-hq.log; false; } &&
python3 "$SKILL/scripts/finish.py" media/videos/scene/1080p60/Explainer.mp4 dns-explainer.mp4 &&
bash "$SKILL/scripts/master.sh" dns-explainer.mp4 &&
bash "$SKILL/scripts/verify.sh" dns-explainer.mp4 review/render-hq.log
```

With a music bed from `music.py`, add `--music audio/music.mp3` to the `finish.py` line. Run Manim from the project folder, because `narrated.py` loads `audio/` relative to it. `finish.py` ducks the bed under the voice with a sidechain, adds the soft `mov_text` caption track from Manim's `.srt`, and writes AAC with `+faststart`.

## Pipelines B and C. Remotion

The starter in `assets/remotion/` renders a captioned film from `script.json` with no scene code. Each segment key shows a placeholder until a component is registered for it in `src/scenes.tsx`.

Build the scratch cut (macOS). It costs nothing and gives the user a full film to approve:

```sh
mkdir dns-film && cd dns-film && mkdir review &&
cp -R "$SKILL/assets/remotion/." . && cp "$SKILL/assets/script.json" . &&
export EXPLAINER_SKILL="$SKILL" && npm install &&
npm run voice:scratch && npm run timeline
```

The block stops when the folder is already there, so nothing in it is replaced. Without `EXPLAINER_SKILL`, `package.json` looks in `~/.claude/skills/explainer-videos`. The scratch voice estimates word times by character count, and `timeline` turns `public/audio/timing.json` into frames in `src/timeline.json`. Then build the scenes. `npm run studio` shows them in the browser and runs until you stop it, so start it in the background. Render the scratch cut to `out/film.mp4`:

```sh
npm run typecheck && npm run render
```

Write `sfx.json` and `music.json` and place the effects and `MUSIC` ([remotion-film.md](references/remotion-film.md)). Then ask what the paid version would buy:

```sh
npm run voice -- --dry-run
npm run sfx -- --dry-run
npm run music -- --dry-run
```

Stop and tell the user these numbers. The seconds of the score are an estimate until the paid voice is there. In pipeline B, show the scratch cut with them and wait for approval of both. Without macOS `say` there is no scratch cut, so get approval of the frozen script and the spending instead, and build the scenes on the paid voice. C needs the approved script and a yes to the spending ([stages.md](references/stages.md)). Then buy the voice first. Give `timeline` the same `--hold` and `--outro` as for the scratch cut:

```sh
npm run voice -- --paid && npm run timeline
```

The score comes after it, because its length follows the paid voice. Set the lengths in `music.json` from the new `src/timeline.json` and run `npm run music -- --dry-run` again. Ask again when it names more seconds than the user said yes to, and whenever a score was bought before, because any change in `music.json` buys a whole new one. Then:

```sh
npm run sfx -- --paid && npm run music -- --paid &&
npm run typecheck && npm run render && npm run master && npm run verify
```

- Scenes cue on words with `cue(key, "word")`, the frame of that word relative to the segment start. It throws when the word is missing, so a script edit cannot silently break a cue.
- Music goes in through `MUSIC` in `src/Film.tsx`. It is ducked per frame by `src/duck.ts`, an automation curve built from the narration timings.
- Sound effects go in as `<Audio>` inside a `<Sequence>` at a level in dB relative to the voice, because `sfx.py` normalises every clip to the narration's loudness. The starter places none. [remotion-film.md](references/remotion-film.md) has the component.
- Pipeline B's design gates (storyboard, art direction, three style versions) are in [remotion-film.md](references/remotion-film.md). Pipeline C's capture and choreography are in [remotion-demo.md](references/remotion-demo.md).

## Scripts

Run each script from the project folder. Every paid script has `--dry-run`, which needs no key.

| Script | Does | Main flags |
|---|---|---|
| `preflight.sh [manim\|remotion\|psychopomp\|all]` | Checks tools, filters, fonts and the key | |
| `narrate.py script.json` | One MP3 per segment plus `timing.json` with word times, via ElevenLabs `/with-timestamps`. Neighbouring text goes along as `previous_text` and `next_text`. Every take is kept in `<out>/.takes/`, so returning to earlier inputs costs nothing | `--out DIR`, `--provider elevenlabs\|say`, `--say-voice NAME`, `--redo k1,k2`, `--dry-run`, `--paid`, `--list-voices` |
| `narrated.py` | `NarratedScene` for Manim. Copy next to `scene.py` | |
| `timeline.py script.json` | Lays segments on a frame timeline for Remotion, with captions. Fails if a segment is missing from `timing.json`, its text changed, or its MP3 is missing. Re-run `narrate.py` after changing voice or settings | `--timing`, `--public`, `--out`, `--fps 30`, `--lead 0.25`, `--tail 0.45`, `--outro 3.0`, `--hold key=sec` |
| `sfx.py sfx.json` | Generates sound effects and normalises each to `--target` on every run | `--out audio/sfx` (`npm run sfx` uses `public/sfx`), `--target -23`, `--redo a,b`, `--dry-run`, `--paid` |
| `music.py music.json` | Generates a music bed from a prompt or a per-chapter composition plan, normalised to `--target` on every run | `--out audio/music.mp3` (`npm run music` uses `public/audio/music.mp3`), `--target -23`, `--redo`, `--dry-run`, `--paid` |
| `finish.py RENDER.mp4 OUT.mp4` | Manim finish. Ducked music bed, soft captions from `RENDER.srt` when it exists, AAC, faststart | `--music FILE`, `--music-db -11` |
| `master.sh VIDEO.mp4 [LUFS]` | Static gain to -16 LUFS plus a -2 dBFS limiter, in place. Keeps caption streams | |
| `verify.sh VIDEO.mp4 [RENDER.log] [LUFS]` | PASS or FAIL for h264, aac, A/V drift, loudness, true peak and `SYNC` lines | |
| `contact_sheet.sh VIDEO OUT.png [COLS] [ROWS]` | Grid of evenly spaced frames, timestamped when ffmpeg has `drawtext` | |
| `loudness.py FILE...` | Prints duration, integrated LUFS and true peak per file | |

Every script makes its new file beside the target and puts it in place only when the work has succeeded, so a failed run leaves what was there. These keep a numbered copy when they are replaced: paid clips, and clips, scores, captions and timelines that you changed by hand or that aren't from the skill (`.built.json` holds what each script made last, to tell them apart). Films and contact sheets are replaced without one, so give a film that you want to keep another name.

`eleven.py`, `loudness.py` and `files.py` are shared modules. `eleven.py` reads the key from `ELEVENLABS_API_KEY`, then `XI_API_KEY`, then `.env.local` or `.env` in the working folder, and retries HTTP 429, 500, 502 and 503.

## Data shapes

`script.json`. Segment order is video order. One to four sentences per segment, so a fix re-records seconds.

```json
{"voice_id": "<voice id>", "model_id": "eleven_multilingual_v2",
 "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
 "segments": {"intro1": "Every good explainer answers one question.", "core1": "..."}}
```

`timing.json`, written by `narrate.py`: `{key: {duration, hash, text, words: [{w, start, end}]}}` in seconds.

`sfx.json`: `{"sounds": {name: {prompt, seconds, influence?, loop?}}}`. Example prompts are in [audio.md](references/audio.md).

`music.json` is the request body for ElevenLabs `POST /v1/music`. Use either `prompt` with `music_length_ms` and `force_instrumental`, or `composition_plan.chunks` with one chunk per chapter, each 3 to 120 seconds.

`src/timeline.json`, written by `timeline.py`, in frames:

```json
{"fps": 30, "total": 1234,
 "segments": [{"key": "intro1", "start": 0, "voice": 8, "end": 230, "audio": "audio/intro1.mp3",
               "words": [["Every", 12, 20]]}],
 "captions": [[12, 95, "Every good explainer answers one question."]]}
```

A segment's scene starts at `start`, its voice at `voice` (`start` plus lead), and the next segment at its `end`.

## Audio levels

`sfx.py` and `music.py` normalise every clip to -23 LUFS by default. Set `--target` to the narration's loudness, which `loudness.py audio/*.mp3` prints. With every clip at one loudness, a placement level is dB relative to the voice.

| Layer | Level | Where it is set |
|---|---|---|
| Music under speech | -17 dB, lifting to -11 in pauses of 1.5 s or more and -8 after the last line | `duck.ts` (Remotion) |
| Music bed, Manim | -11 dB under the voice before a sidechain duck keyed on the voice | `finish.py --music-db` |
| Sound effects | Accents sat a median of about 24 dB under voice peaks in Sam's mix, never within 6 dB | the `<Audio volume>` per placement |
| Master | -16 LUFS integrated, true peak at or below -1 dBTP | `master.sh`, checked by `verify.sh` |

[audio.md](references/audio.md) has voice settings, SFX and music prompts, the three ducking methods and costs.

## Deliver

`verify.sh` must pass, and the last contact sheet must have been looked at. Then report:

- the output path, duration and resolution,
- loudness and true peak from `verify.sh`,
- ElevenLabs characters, SFX seconds and music length generated, from the dry runs,
- the voice. When the film speaks with the free macOS voice, say that Apple allows it only in personal, non-commercial films that aren't published ([Setup](#setup)). If nobody was asked about a paid one, name the billable characters the ElevenLabs voice would cost, and ask whether you should make it,
- anything not verified, such as a fact you could not source or a frame you did not check.

## References

Read only what the current stage needs.

| File | Read when |
|---|---|
| [stages.md](references/stages.md) | Planning the run. Stage order, gates and Sam's prompts per stage |
| [manim.md](references/manim.md) | Building pipeline A, including parallel chapter workers for long videos |
| [manim-style.md](references/manim-style.md) | Before the first Manim scene. Look, layout rules and Manim gotchas |
| [remotion-film.md](references/remotion-film.md) | Building pipeline B. Design gates, scenes, cues and the scratch-voice cut |
| [remotion-demo.md](references/remotion-demo.md) | Building pipeline C. Capturing the real app and choreographing it |
| [psychopomp.md](references/psychopomp.md) | Building pipeline D |
| [recordings.md](references/recordings.md) | Editing real footage with video-edit-cli |
| [audio.md](references/audio.md) | Any voice, SFX or music work, and mixing |
| [review.md](references/review.md) | Every draft. Frame checklist, feedback rounds and how Sam steers |
