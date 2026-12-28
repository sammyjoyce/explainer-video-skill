# Illustrated Remotion film (pipeline B)

A narrated, illustrated film with sound design and a chapter-aware score, built on the skill's Remotion starter in `../assets/remotion/`. Sam made one with this pipeline. It ran 9:12 (revised cut 9:28) at 1920x1080 and 30 fps, with captions drawn in frame and a Kurzgesagt-leaning SVG world. The production session took about 4 h 24 min and about 10 of his prompts. Use this pipeline when the user wants a polished film, usually from a script they already have.

## Contents

- Requirements
- Stage gates
- The video-skill design package
- Set up the starter
- Write script.json
- Scratch cut
- Scenes, cues and chapters
- Paid voice
- Sound effects
- Music
- Master and verify
- Where the skill differs from Sam's harness
- Gotchas

## Requirements

| Tool | Version | Note |
|---|---|---|
| Node | 24.22.2 or 26.8.1 | |
| `remotion`, `@remotion/cli` | 4.0.538 | Pinned in the starter's `package.json`. Larger companies need a paid licence, see below |
| `react`, `react-dom` | 19.3.1 | `@types/react` 19.3.0 |
| TypeScript | 5.9.3 | |
| Python | 3.9+ | The skill's scripts use the standard library only |
| ffmpeg, ffprobe | 9.x with `libx264`, `loudnorm`, `ebur128`, `alimiter` | `drawtext` (Homebrew `ffmpeg-full`) adds timestamps to contact sheets |
| macOS `say` | | Free scratch voice, for personal, non-commercial projects only ([SKILL.md](../SKILL.md#setup)) |
| ElevenLabs | Paid | Voice, sound effects, music. Key in `ELEVENLABS_API_KEY` |
| Refero MCP | Optional | Style research for art direction. Install with `claude mcp add --transport http refero https://api.refero.design/mcp` |

Remotion has a licence of its own. It is free for individuals, non-profits and companies with up to 3 employees, also for commercial films. Larger companies need a paid one ([terms](https://www.remotion.dev/license), read for 4.0.538). If the film is for such a company, tell the user before you start.

Sam bundled Inter (Latin WOFF2, OFL) in `public/fonts/`. Bundle whichever font the art direction picks, so every render machine draws the same type. The starter's `FONT` stack falls back to system fonts.

Run `bash "$SKILL/scripts/preflight.sh" remotion` before anything paid.

## Stage gates

Sam described this pipeline's order in his own words:

```text
research -> write script -> refine script -> fact check -> storyboard -> refine storyboard -> art style * 3 versions -> write "harness" (react + ffmpeg) -> first version -> feedback -> feedback -> feedback -> feedback -> voice generation -> sfx generation -> feedback -> music generation -> balancing audio
```

Stop at each gate, show the user the artefact, and wait for approval before the next stage. His prompts for every stage are in [stages.md](stages.md). Feedback handling and the per-frame checklist are in [review.md](review.md).

| Gate | Show the user | Files |
|---|---|---|
| 1. Brief and script | The brief first. Then the fact-checked script in five parts: Hook about 10%, Intro 10%, Content 60%, Summary 15%, Outro 5% | `brief.md`, `script.md`, `claims.md` |
| 2. Storyboard | Shots with frame timing, visual layers, animation intent and narration sync points. Sam's had 37 shots | `storyboard.md`, `design-spec.md`, `PROGRESS.md` |
| 3. Art direction | Three style versions, each rendered from real components | `GRAPHICS-ART-DIRECTION.md`, `graphics-preview/` |
| 4. First version | The whole film with the free scratch voice | `out/film.mp4`, `review/sheet-N.png` |
| 5. Feedback | One render per round. Sam ran four rounds before paying for voice | `review/` |
| 6. Voice | The cut re-timed to the paid take | `public/audio/` |
| 7. Sound effects | The planned mix, then the render with effects. Sam ran one feedback round here | `sfx.json`, `src/sfx.tsx` |
| 8. Music | The plan before generating, then the scored render | `music.json` |
| 9. Balance | The mastered file, passing `verify.sh` | `out/film.mp4` |

**Script.** Sam started this film from a script he supplied. Who drafted it was not recovered. His kickoff, with `video-skill` loaded:

> create an explainer video starting from the script in @script.md

Fact-check the script, then freeze the wording. After gate 6, every changed segment is a paid regeneration.

**Storyboard.** Every shot changes something on screen. Introduce objects once and transform them rather than replacing them. Give comparisons one difference per beat.

**Art direction.** Sam's prompt for this stage was not recovered, and neither was how he picks one of the three versions. The film shipped with these artefacts:

- `GRAPHICS-ART-DIRECTION.md` with a "reference lock" on one named Kurzgesagt piece. It lists the traits to keep (layered environments, three related tones per material, warm light against cool shadow, expressive characters) and a decision ledger that maps each choice to its source and constraint.
- Secondary references from the Refero style library.
- `graphics-preview/`, holding stills and a preview reel rendered from the real Remotion components, plus before and after frames at matching timestamps.

Render the three versions with the harness, not an image model. Every preview found for this pipeline was harness-rendered. Keep palette, type and stroke tokens in one module, swap the module per version, and render the same key frames for each:

```sh
npx remotion still src/index.ts Film review/style-a-f300.png --frame=300
npx remotion still src/index.ts Film review/style-a-f300-q.png --frame=300 --scale=0.25
```

Judge each version at full resolution. Then check that the focal object still reads in the quarter-resolution still.

## The video-skill design package

`video-skill` drafted the storyboard, design spec and progress file for Sam's film. It is a skill by somebody else and you don't need it: [stages.md](stages.md) covers the same steps. Ask the user before you install it. This takes the commit that was read for this guide (it only writes documents) into the project. Run it from the project root:

```sh
D=$(mktemp -d) &&
git clone -q https://github.com/promptmetrics/video-skill "$D/repo" &&
git -C "$D/repo" checkout -q 544723f3c185ffa67d158958eb1d0fee128a1781 &&
mkdir -p .claude/skills && cp -R "$D/repo/skills/video-skill" .claude/skills/
```

- Pi reads `.agents/skills/` instead, so use that folder there.
- Copy the whole folder. One skill installer copied only `SKILL.md` and dropped the files beside it.
- Check the `description:` line of `video-skill/SKILL.md` before first use. An unquoted colon in it broke loading for Sam (`Nested mappings are not allowed in compact mappings`). Wrap the whole description in double quotes.
- It stops at the design package. Sam had to ask again for the build:

  > Great! Now make it a full video, using command line tools, and eleven labs v4 voice for narration (key is on my path). Use whatever you need via nix if not already available

  Once the user approves the package, carry on into the build below without being asked.

Sam's sound-effect and music prompts pointed the agent at ElevenLabs' own skills (`https://github.com/elevenlabs/skills`, folders `sound-effects` and `music`). The skill's `sfx.py` and `music.py` make the same API calls, so those skills are optional reading.

## Set up the starter

```sh
SKILL=~/.claude/skills/explainer-videos          # the folder holding SKILL.md
mkdir dns-film && cd dns-film && mkdir review &&
cp -R "$SKILL/assets/remotion/." . &&
cp "$SKILL/assets/script.json" . &&
export EXPLAINER_SKILL="$SKILL" &&
npm install
```

The block stops when the folder is already there, so nothing in it is replaced. `EXPLAINER_SKILL` is only needed when the skill is not at `~/.claude/skills/explainer-videos`.

| File | What it holds | Edit it? |
|---|---|---|
| `package.json` | Scripts `voice:scratch`, `voice`, `timeline`, `sfx`, `music`, `master` and `verify` call the skill's scripts through `${EXPLAINER_SKILL:-$HOME/.claude/skills/explainer-videos}`. `studio` and `render` call Remotion, and `typecheck` calls TypeScript (`tsc --noEmit`) | Add scripts as needed |
| `src/timeline.ts` | Types for `src/timeline.json` and three exports: `TL` (the whole timeline), `segment(key)`, and `cue(key, word, nth = 1, offset = -6)` | No |
| `src/scenes.tsx` | `SCENES`, a registry from segment key to component. `Placeholder`, drawn for any key without a scene. `BG` and `FONT` | Yes. This is the film |
| `src/Film.tsx` | One `<Sequence>` per segment for its scene and one for its voice clip, the music `<Audio>`, and `Captions`. `MUSIC` stays `null` until a score exists | Set `MUSIC`, mount `<Sfx />` |
| `src/duck.ts` | The music gain curve, precomputed per frame from the narration in `timeline.json`. See [audio.md](audio.md) | No |
| `src/Root.tsx` | The `Film` composition, `TL.total` frames at `TL.fps`, 1920x1080 | Add review compositions |
| `remotion.config.ts` | JPEG frames at quality 92, h264. This is Sam's config without `setConcurrency(8)` | Rarely |

`timeline.py` writes `src/timeline.json` in frames:

```text
{fps, total, segments: [{key, start, voice, end, audio, words: [[w, from, to]]}], captions: [[from, to, text]]}
```

`start` is when a segment's scene begins. `voice` is when its clip begins (`start` plus `--lead`). `end` is `voice` plus the clip, `--tail` and any `--hold`. The next segment starts at the previous `end`, and the film ends `--outro` seconds after the last one.

## Write script.json

Convert the approved `script.md` and storyboard into `script.json`:

```json
{"voice_id": "<from narrate.py --list-voices>", "model_id": "eleven_v4",
 "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "style": 0.2, "use_speaker_boost": true},
 "segments": {"ch1_hook": "...", "ch1_problem": "...", "ch2_first": "..."}}
```

- Make one segment per narration beat, each one visual thought of 1 to 4 sentences. Sam's film had 104 beats in seven chapters. Short segments mean a fix re-records seconds, not minutes.
- Name keys `<chapter>_<beat>`. The chapter helpers below split on the first underscore. Key order is film order.
- The model and settings above are the ones Sam's film used. His `tts.py` preferred an Australian narrator voice. Voice choice is covered in [audio.md](audio.md).
- Replace the placeholder `voice_id`, or set `ELEVENLABS_VOICE_ID`. `narrate.py` treats a value starting with `<` as unset and falls back to the env var.
- Captions show exactly the words in `script.json`. Sam's `tts.py` had a `SPOKEN` table that rewrote numbers and dates for the voice while captions kept the script text. The skill has no such table. If the voice misreads a number or name, respell it in `script.json`, and the caption shows that spelling too.

## Scratch cut

```sh
npm run voice:scratch     # free macOS say take: one MP3 per segment in public/audio, plus timing.json
npm run timeline          # src/timeline.json
npm run typecheck
npm run render            # out/film.mp4, h264 at CRF 16
bash "$SKILL/scripts/contact_sheet.sh" out/film.mp4 review/sheet-1.png 4 3
```

To scrub through it in the browser, start the studio beside your other work. It runs until you stop it:

```sh
npm run studio
```

`tests/smoke_remotion.sh` in the skill repo runs this sequence end to end, then `master` and `verify`.

- Render once with only `Placeholder` scenes before building any. This tracer render proves the toolchain, clips and timeline on the machine that will render.
- `voice:scratch` uses the default macOS voice at 175 words per minute. Sam's scratch voice was Karen (en-AU). Use `npm run voice:scratch -- --say-voice Karen`.
- Scratch word times are spread by character count, so cues land near the word, not on it. Judge picture and pacing in this cut, not sync.
- Write each review round to a new file name (`sheet-2.png`, `sheet-3.png`). The Read tool can serve a stale image for a reused path. Look at the sheet with the Read tool, then scrub suspect spots in the studio.

## Scenes, cues and chapters

`Film` mounts `SCENES[key] ?? Placeholder` inside `<Sequence from={start} durationInFrames={end - start}>`. Inside a scene, `useCurrentFrame()` counts from the segment's start, and `cue()` returns frames on the same clock. `src/scenes.tsx` has a worked `Intro` scene.

`cue(key, word)` returns the frame where the first match of `word` is spoken, 6 frames early so the picture leads the voice. Pass a list for alternate spellings, `nth` for a repeated word, and `offset` to shift. It throws when the word is missing, so a script edit that drops a cue word fails the render instead of drifting out of sync.

**Chapters.** Sam's film had seven chapters, one component each (`scenes/ch1.tsx` to `ch7.tsx`), sharing art modules (`kit.tsx`, `characters.tsx`, `backdrops.tsx`, `font.ts`). With the starter:

1. Put each chapter's scenes in `src/scenes/ch1.tsx` and so on, and spread them into `SCENES`. Shared art goes in `src/kit.tsx`.
2. Pause between chapters with `--hold` on each chapter's last segment. The hold extends that segment, so its scene stays on screen and the next chapter starts later.
3. When objects must persist across the segments of one chapter, mount one component for the whole chapter. Render it in a `<Sequence>` over `chapterSpan(id)`, skip that chapter's keys in the per-segment map in `Film.tsx`, and cue with `chapterCue()`:

```ts
// src/chapters.ts
import { cue, segment, TL } from "./timeline";

/** Segment keys are named <chapter>_<beat>, for example ch2_reveal. */
export const chapterOf = (key: string) => key.split("_")[0];

export const chapterSpan = (id: string) => {
  const segs = TL.segments.filter((s) => chapterOf(s.key) === id);
  if (segs.length === 0) throw new Error(`No segments for chapter ${id} in timeline.json`);
  return { start: segs[0].start, end: segs[segs.length - 1].end };
};

/** Like cue(), but relative to the start of the chapter that holds segment `key`. */
export const chapterCue = (key: string, word: string | string[], nth = 1, offset = -6) =>
  segment(key).start + cue(key, word, nth, offset) - chapterSpan(chapterOf(key)).start;
```

**Timing.** Sam's `timeline.py` constants, verbatim:

```python
FPS = 30
PRE = {1: 2.5}; PRE_DEFAULT = 1.0; TAIL = 0.5
END_HOLD, FINAL_CARD, SOURCES_CARD = 2.0, 6.0, 7.0
```

`PRE` is chapter pre-roll, 2.5 s before chapter 1 and 1.0 s before the others. His final cut used a 0.3 s gap between beats with the voice sped to 1.15x. The skill's equivalents:

| Sam's harness | The skill's `timeline.py` |
|---|---|
| Gap between beats | `--tail` plus `--lead`. Defaults 0.45 + 0.25 = 0.7 s |
| 1.0 s chapter pre-roll | `--hold <previous chapter's last key>=1.0` |
| Per-beat punchline holds | `--hold key=seconds` |
| End hold plus final card plus sources card | `--outro 15` |
| Voice tempo 1.15x | None |

`timeline.py` has no per-chapter pre-roll. `--lead` applies to every segment. Pass flags through npm, and repeat them on every re-run:

```sh
npm run timeline -- --hold ch1_close=1.0 --hold ch2_close=1.0 --outro 15
```

## Paid voice

Run this after the user approves the scratch cut and says yes to what the dry run lists. Approval of the cut alone is no permission to spend:

```sh
npm run voice -- --dry-run      # segments to generate and billable characters, no API call
```

Tell the user what it lists and stop. Only after their yes to that:

```sh
npm run voice -- --paid         # ElevenLabs take with real word timings
npm run timeline -- --hold ch1_close=1.0 --hold ch2_close=1.0 --outro 15    # the same flags as the scratch cut
npm run typecheck && npm run render
```

- Switching provider swaps every clip, so the first paid dry run lists every segment.
- `narrate.py` keeps every take in `public/audio/.takes/`, for its segment, text, voice, model and settings. Running `voice:scratch` after paying swaps the scratch takes back in, and the next `npm run voice` restores the paid takes without a new charge. The dry run says which segments it would restore. Never delete `.takes/`.

- An edited segment regenerates alone. `npm run voice -- --redo ch3_reveal --paid` re-takes a clip you don't like. A retake is bought again, so the user's yes has to cover it too. The earlier take stays in `.takes/` under a number ([audio.md](audio.md) says how to go back to it).
- Listen to the clips, or at least check durations, before re-timing. `python3 "$SKILL/scripts/loudness.py" public/audio/*.mp3` prints duration, LUFS and true peak per clip. Note the narration's typical LUFS. Sound effects and music are normalised to it.

## Sound effects

Sam's prompt to add them:

> This is great! But it needs sound effects. see https://github.com/elevenlabs/skills/tree/main/sound-effects and include them in a new generated video and sebd to `<device>` again

Plan the mix before generating. Sam's first pass was too loud. Prompts, the soft palette and the loudness rules are in [audio.md](audio.md). Generate into `public/` so `staticFile()` can reach the clips. The yes to the voice doesn't cover the effects, so tell the user what the dry run lists and wait for theirs:

```sh
npm run sfx -- --dry-run
```

Tell the user what it lists and stop. Only after their yes to that:

```sh
npm run sfx -- --target -23 --paid    # --target: LUFS of the narration
```

Every clip lands at the narration's loudness, so a placement level is dB relative to the voice. Sam's placement rules, verbatim from his `sfx.ts` header:

```ts
// Rules: a list on screen ticks for every item or not at all · one accent per visual event · plucks only for key reveals ·
// whooshes only for real moves · <on-screen object> sounds only when it moves · on-screen objects keep their own sound.
```

His soft-palette levels after the correction below were `soft_tick` -14, `soft_pluck` -22, `soft_thud` -15, `soft_whoosh` -17, `soft_swell` -17 and `chime_final` -13 dB relative to the voice. Each hit reused the storyboard cue of the visual it accompanied.

Place each hit as an `<Audio>` inside a `<Sequence>` that starts on a cue word:

```tsx
// src/sfx.tsx
import { Audio, Sequence, staticFile } from "remotion";
import { cue, segment } from "./timeline";

// dB relative to the voice. sfx.py normalised every clip to the narration's loudness.
const LEVEL_DB = { soft_tick: -14, soft_pluck: -22, soft_thud: -15, soft_whoosh: -17, soft_swell: -17, chime_final: -13 };
type Sound = keyof typeof LEVEL_DB;

// [segment key, cue word, sound, trim dB]
const HITS: [string, string, Sound, number?][] = [
  ["ch1_hook", "ours", "soft_pluck"],
  ["ch2_first", "box", "soft_tick", -2],
];

export const Sfx = () => (
  <>
    {HITS.map(([key, word, sound, trim = 0]) => (
      <Sequence key={`${key}-${word}-${sound}`} from={segment(key).start + cue(key, word)}>
        <Audio src={staticFile(`sfx/${sound}.mp3`)} volume={Math.pow(10, (LEVEL_DB[sound] + trim) / 20)} />
      </Sequence>
    ))}
  </>
);
```

Mount `<Sfx />` in `Film.tsx` next to the voice sequences. `cue()` lands the hit 6 frames before the word, the same frame the scene's visual uses, so sound and picture coincide. For a looping bed generated with `"loop": true`, give its `<Sequence>` a `durationInFrames` and its `<Audio>` the `loop` prop.

Sam's feedback on the first mix:

> The sfx is far too loud... we are wanting the video to be like `<reference channel URL>`

The reference was Kurzgesagt. The agent moved effects from a median of 9.5 dB under the voice to 22.5 dB under, with fewer hits and lower beds.

## Music

Sam's prompt:

> Yes, do that now. See https://github.com/elevenlabs/skills/tree/main/music for more
>
> Have a plan before generating. We can reorder, and change levels of sfx etc. I want it to be polished, so the ambient music and sfx need to be tight and tidy

Show the plan before generating. Sam's score was one `music_v2_5` composition-plan request with one chunk per chapter, so the music changes with the film. Chunk text and styles are in [audio.md](audio.md). Take the chunk lengths from the final timeline:

```sh
python3 - <<'EOF'
import json
tl = json.load(open("src/timeline.json"))
spans = {}
for s in tl["segments"]:
    spans.setdefault(s["key"].split("_")[0], [s["start"], s["end"]])[1] = s["end"]
spans["end cards"] = [tl["segments"][-1]["end"], tl["total"]]
for name, (a, b) in spans.items():
    print(f"{name:>10}: duration_ms {round((b - a) * 1000 / tl['fps'])}")
EOF
```

- Each chunk must be 3 to 120 s, and `music.py` rejects anything else. Split a long chapter into two chunks.
- The end-card chunk is `--outro` long, so set `--outro` to 3 s or more. Sam's end cards ran 15 s.
- When the timeline changes length, re-run the snippet. A new length means a new score that is bought again, so it needs a new dry run and a new yes. Settle the length first.
- Tell the user the seconds the dry run names and wait for their yes. The yes to voice or effects doesn't cover the score.

```sh
npm run music -- --dry-run
```

Tell the user what it lists and stop. Only after their yes to that:

```sh
npm run music -- --target -23 --paid    # only after that yes
```

Then set `const MUSIC: string | null = "audio/music.mp3";` in `Film.tsx`. `duck.ts` holds the score at -17 dB under speech, lifts it to -11 dB in pauses of 45 frames or more, and to -8 dB after the last line. It needs no edits. The constants and the alternatives are in [audio.md](audio.md). The score alone cost 3,792 ElevenLabs credits on Sam's film, planned at about $1.40.

## Master and verify

```sh
npm run render &&
npm run master &&
bash "$SKILL/scripts/contact_sheet.sh" out/film.mp4 review/sheet-N.png 4 3 &&
npm run verify &&
ffmpeg -hide_banner -nostats -i out/film.mp4 -af volumedetect -f null - 2>&1 | grep max_volume   # below 0 dB
```

- The lines hang together with `&&`, because a failed render leaves the old film in `out/`.
- `npm run master` applies a static gain to -16 LUFS and a limiter at -2 dBFS, in place. `npm run verify` checks h264, aac, A/V drift up to 1.5 s, -16 LUFS within 1 LU and true peak at or below -1 dBTP.
- `master.sh` avoids `loudnorm` on purpose. Its dynamic mode can pump the score against the ducking curve.
- `verify.sh` exits 1 on any FAIL. Fix the cause and re-run before delivery. Skip its log argument here. The `SYNC` check is for Manim renders.
- Listen for the music sitting audibly lower under speech than in pauses. Sam's final mix measured -16.3 LUFS and -1.7 dBTP, with the music 16.5 LU under the narration and 11.7 LU under in pauses. If a section sounds wrong, `MUSIC_CURVE` in `duck.ts` holds the automation in dB per frame.
- Delivery steps (Taildrop, upload, the message to post) are in [stages.md](stages.md).

## Where the skill differs from Sam's harness

| Sam's harness | The skill |
|---|---|
| `timeline.json` with `chapters`, `beats`, `shots`, `marks`, `captions` | `segments` with word frames, plus `captions`. Chapters come from key names |
| Voice sped to 1.15x with ffmpeg `atempo`, word times rescaled | No tempo option |
| `SPOKEN` table rewriting numbers and dates for the voice only | None. Captions show the spoken text |
| Separate caches in `public/vo/say/` and `public/vo/elevenlabs/` | One folder, `public/audio/` |
| `music.py` ran speech-to-text over the score to catch vocals, detected its key, and pitch-shifted tonal effects into it | None of these. Listen for vocals, and keep `vocals` in the negative styles |
| `stills.mjs`, `graphics-review.mjs` and a graphics review composition | `npx remotion still`. Add a review composition to `Root.tsx` when needed |
| One `final` npm script chaining every step | Run the steps one gate at a time |

## Gotchas

- `staticFile()` sees only `public/`. `npm run sfx` and `npm run music` write there. `sfx.py` and `music.py` run directly default to `audio/...`, so pass `--out public/...` yourself.
- A missing cue word fails the render with ``cue "word" (#1) not in segment key``. The script changed, so update the cue.
- `timing.json is stale for 'key'; run narrate.py first` means `script.json` changed after the last voice run.
- Raw ElevenLabs effects range from -7 to -29 LUFS. Place only the normalised clips in `public/sfx/`, never the files in `public/sfx/raw/`.
- `ELEVEN_API_KEY` is not read. The scripts read `ELEVENLABS_API_KEY`, then `XI_API_KEY`, then `.env.local` or `.env`. `preflight.sh` flags the wrong name.
- The first effects pass came out too loud. Agree levels and a reference video before generating.
- `video-skill` stops after the design package, and its unquoted description can break loading. Both are covered above.
