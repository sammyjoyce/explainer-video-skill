# Pipeline A, the narrated Manim explainer

This is Sam's 3Blue1Brown-style pipeline. Narration comes first, the animation is timed to its words, and the render is checked before anyone sees it. One narration segment is one visual thought.

```
brief → storyboard → script.json → narrate.py → scene.py (NarratedScene) → draft render -ql
      → SYNC check → review frames → fix → final render -qh → finish.py → master.sh → verify.sh → deliver
```

Contents:

1. Install and preflight
2. Set up the project
3. Brief and storyboard
4. Narration
5. Animate with NarratedScene
6. Draft render and SYNC check
7. Review loop
8. Final render, finish, master, verify
9. Music, sound effects and captions
10. Long videos and parallel chapters
11. Evidence from Sam's films

Visual language, layout rules and Manim gotchas live in [manim-style.md](manim-style.md). Audio settings live in [audio.md](audio.md). The general frame review loop is in [review.md](review.md).

## 1. Install and preflight

```sh
bash "$SKILL/scripts/preflight.sh" manim
```

It checks ffmpeg and ffprobe (with `libx264` and the `loudnorm`, `ebur128`, `sidechaincompress`, `amix`, `afade`, `alimiter`, `silenceremove` filters), python3, the ElevenLabs key, macOS `say`, `manim`, and a sans and a monospace font. It never prints the key. Fix every FAIL before writing narration.

- **Manim on macOS and most Linux.** `brew install cairo pango pkg-config`, then `uv tool install manim` and `uv tool update-shell`. Sam's Mac runs 0.22.0 as a uv tool.
- **Manim on NixOS.** `pip install manim` fails building pycairo. Run `nix build --no-link --print-out-paths nixpkgs#manim` and call its `bin/manim`, or `nix build --out-link build/manim nixpkgs#manim` and use `build/manim/bin/manim`.
- **ffmpeg.** `brew install ffmpeg-full` has `drawtext`, so contact sheets carry timestamps. Plain `ffmpeg` renders fine, and `contact_sheet.sh` then skips the timestamps with a warning.
- **Text.** Prefer `Text`, `MarkupText` and `Code` (Pango) over `Tex` and `MathTex`. `Tex` and `MathTex` need a TeX distribution (TeX Live, or MacTeX on macOS) with `latex` and `dvisvgm` on PATH. If the topic needs real equations, check `command -v latex dvisvgm` prints both paths before writing any.
- **Fonts.** Run `fc-list : family` and pick fonts that exist. The starter uses `Avenir Next` and `Menlo` (macOS). Elsewhere use Inter or Noto Sans and `Noto Sans Mono`.
- **Key.** The scripts read `ELEVENLABS_API_KEY`, then `XI_API_KEY`, then `.env.local` or `.env` in the working directory. They never read `ELEVEN_API_KEY`. The free scratch voice (`--provider say`) needs no key, so without one, say so and go on with the scratch voice. Apple allows it only in personal, non-commercial projects ([SKILL.md](../SKILL.md#setup)). Without a key and without macOS `say`, stop before writing narration-dependent code, or produce a captions-only cut if the user accepts that. Do not mix voiced and silent segments.

There is no `manim.cfg`, `requirements.txt` or Makefile in any of Sam's Manim projects. Manim's defaults apply (Cairo renderer, 854x480 at 15 fps for `-ql`, 1920x1080 at 60 fps for `-qh`).

## 2. Set up the project

```sh
mkdir dns-explainer && cd dns-explainer && mkdir review &&
cp "$SKILL/assets/script.json" "$SKILL/assets/manim/scene.py" "$SKILL/scripts/narrated.py" .
```

The block stops when the folder is already there, so nothing in it is replaced.

Only `narrated.py` is copied, because `scene.py` imports it. Every other script runs in place from `$SKILL/scripts/`.

```text
<project>/
  brief.md  storyboard.md  script.json  scene.py  narrated.py
  audio/    <key>.mp3 per segment, timing.json, optional music.mp3 and sfx/
  media/    Manim output (videos/scene/480p15/, videos/scene/1080p60/)
  review/   contact sheets, single frames, render logs
  src/      sparse clones of any repo the video explains
  <topic>.mp4  <topic>.srt
```

Run `manim` from the project folder. `narrated.py` reads `audio/` relative to the working directory.

If the video is about code, read the actual source (sparse-clone repos into `src/`), not just READMEs. Every claim on screen should trace to something you read.

The smoke test runs the whole chain with the scratch voice. Use it to check a machine before a real job:

```sh
tests/smoke_manim.sh                                   # from the skill repo, in a temporary folder
tests/smoke_manim.sh /tmp/evs-smoke                    # keep the work folder
MANIM=build/manim/bin/manim tests/smoke_manim.sh       # a manim that is not on PATH
```

Its sequence is the minimal working pipeline:

```sh
python3 "$SKILL/scripts/narrate.py" script.json --out audio --provider say
manim -ql --disable_caching scene.py Explainer > review/render.log 2>&1 || { tail -30 review/render.log; false; } &&
python3 "$SKILL/scripts/finish.py" media/videos/scene/480p15/Explainer.mp4 explainer.mp4 &&
bash "$SKILL/scripts/master.sh" explainer.mp4 &&
bash "$SKILL/scripts/contact_sheet.sh" explainer.mp4 review/sheet-1.png 4 3 &&
bash "$SKILL/scripts/verify.sh" explainer.mp4 review/render.log
```

## 3. Brief and storyboard

Write both before any code.

`brief.md` holds the audience and prerequisites, the one question the video answers, the misconception to dislodge, the central visual metaphor, the "aha" moment, and the target length (roughly 150 spoken words per minute).

`storyboard.md` has one row per segment:

| key | narration | what changes on screen | persistent objects | cue words |
|---|---|---|---|---|

- One idea per segment, 1 to 4 sentences. Short segments are cheap to re-record and easy to sync.
- Every segment changes something on screen. Show, then say. Never read on-screen text aloud verbatim.
- Introduce objects once and transform them rather than replacing them, so the viewer tracks identity.
- Name the words that trigger reveals (cue words). Write the narration so each cue word appears exactly once in its segment.
- For comparisons, show one difference per card or beat, not one dense table.

Then read [manim-style.md](manim-style.md).

## 4. Narration

`script.json` lists segments in video order. The keys match the storyboard.

```json
{"voice_id": "<voice id>", "model_id": "eleven_multilingual_v2",
 "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
 "segments": {"intro1": "...", "intro2": "..."}}
```

There is no default voice. `voice_id` falls back to `ELEVENLABS_VOICE_ID`. List candidates with `python3 "$SKILL/scripts/narrate.py" --list-voices`. Sam's Manim default was the premade narrator "Brian" on `eleven_multilingual_v2`, the most stable model for long-form. `eleven_v4` is more expressive.

```sh
python3 "$SKILL/scripts/narrate.py" script.json --out audio --provider say   # free macOS scratch take
python3 "$SKILL/scripts/narrate.py" script.json --out audio --dry-run        # segments to make, billable characters
```

Tell the user what it lists and stop. Only after their yes to that:

```sh
python3 "$SKILL/scripts/narrate.py" script.json --out audio --paid           # paid take, only after a yes from the user, cached per segment
```

A retake is bought again, so the user's yes has to cover it too:

```sh
python3 "$SKILL/scripts/narrate.py" script.json --out audio --redo intro2 --paid    # re-take one segment
```

- Write for the ear. Spell out symbols ("five minute timeout", "proto"), avoid parentheses and slashes, and write names phonetically if the voice mispronounces them. [audio.md](audio.md) has the full rules.
- Listen to the clips, or at least check the durations `narrate.py` prints, before animating. Durations come from `ffprobe`, never word-count estimates.
- Changing one segment's text regenerates only that segment. Neighbours keep their audio.
- A scratch take has word times spread by character count, so its cues are approximate. Build and review the draft against it, but the SYNC check in section 6 must pass again on the paid take. Switching provider swaps every clip. Paid takes stay in `audio/.takes/`, so switching back restores them without a new charge.

`audio/timing.json` is what the scene reads:

```json
{"intro1": {"duration": 7.31, "hash": "...", "text": "...",
            "words": [{"w": "First", "start": 0.12, "end": 0.41}]}}
```

## 5. Animate with NarratedScene

`scene.py` subclasses `NarratedScene` from `narrated.py`. `from narrated import *` also re-exports Manim's names.

| Call | Effect |
|---|---|
| `self.say(key, gain=None)` | Starts `audio/<key>.mp3` now and queues its captions. Raises if the previous segment has no `done()`. |
| `self.at(word, nth=1, offset=-0.2)` | Waits until 0.2 s before the nth occurrence of `word` is spoken. `word` may be a tuple of spellings. Raises `KeyError` if the word is not in the segment. |
| `self.remaining()` | Seconds left in the clip plus `PAD`, at least one frame. Use it as the `run_time` budget of the last animation. |
| `self.done()` | Waits out the clip plus `PAD` (0.35 s), then closes the segment. |

The log lines that matter:

- `SYNC <key>: cue '<word>' late by N s` means the animations before `at()` ran more than 0.3 s past the word.
- `SYNC <key>: overran by N s` means the segment's animations ran past the clip end plus `PAD`.

`done()` tolerates one frame of overrun before it prints, because Manim rounds each `play` and `wait` up to whole frames. At 15 fps drafts that is 0.067 s. At 60 fps the floor of 0.05 s applies.

Captions come free. `say()` calls `add_subcaption` per caption line (at most 42 characters, or broken at `. ? ! ; :`), so Manim writes `Explainer.srt` next to the MP4 with the script's own spelling.

The starter `scene.py` has Sam's base palette and helpers (`T`, `box`, `chip`, `header`), a `clear()` that fades out everything on screen, and three parts (`intro`, `core`, `outro`) that each run `say`, animate, cue with `at`, and close with `done`. Replace its segments with yours. The shape from Sam's skill (his scene built `cards` earlier):

```python
class Explainer(NarratedScene):
    def construct(self):
        self.camera.background_color = BG
        for part in (self.intro, self.core, self.outro):
            part()

    def intro(self):
        self.say("intro1")
        title = Text("codemode", font="Noto Sans Mono", font_size=72)
        self.play(Write(title), run_time=1.5)
        self.at("opposite")                      # reveal lands on the spoken word
        self.play(title.animate.to_edge(UP), FadeIn(cards, shift=UP))
        self.done()                              # waits out the clip + 0.35 s
        self.play(*[FadeOut(m) for m in self.mobjects])
```

Sam's newest film used a longer palette, one colour per entity:

```python
ENTITY_A = BLUE_C
ENTITY_B = PURPLE_B
ENTITY_C = GOLD_C
ENTITY_D = TEAL_C
ENTITY_E = MAROON_B
OK = GREEN_C
BAD = RED_C
WARN = YELLOW_C
```

The starter has only `ENTITY_A = BLUE_C` and `ENTITY_B = GOLD_C`. When you add an entity, give it a colour no other entity uses, such as `PURPLE_B`, `TEAL_C` or `MAROON_B`. Keep one colour per entity for the whole video.

The same film added a `card` helper for one-difference-per-card comparisons:

```python
def card(title, lines, color, width=11, size=26):
    head = T(title, 34, color, weight=BOLD)
    body = VGroup(*[T(l, size) for l in lines]).arrange(DOWN, aligned_edge=LEFT, buff=0.22)
    col = VGroup(head, body).arrange(DOWN, aligned_edge=LEFT, buff=0.35)
    rect = RoundedRectangle(corner_radius=0.2, width=max(width, col.width + 0.8), height=col.height + 0.7,
                            stroke_color=color, fill_color=color, fill_opacity=0.08)
    col.move_to(rect)
    return VGroup(rect, col)
```

Rules:

- Every `say()` is closed by `done()` before the next `say()`. Animations between them must fit the clip.
- One `Scene` class for the whole video is simplest. Audio is laid down once and the render is the master. Over about 8 minutes, see section 10.
- Use `self.remaining()` as the `run_time` of the last animation in a segment, capped by a sensible maximum (`run_time=min(1.0, self.remaining())`).
- Land reveals with `at()`, never with a fraction of the clip duration. When `at()` reports a late cue, shorten the earlier animations. Do not ignore it.
- Transitions between segments (FadeOuts) run after `done()` and add silence. Keep them 0.4 to 0.8 s.

## 6. Draft render and SYNC check

```sh
manim -ql --disable_caching scene.py Explainer > review/render.log 2>&1 || { tail -30 review/render.log; false; } &&
! grep '^SYNC' review/render.log
```

A failed render prints the last 30 lines of its log and stops the block, and so does a `SYNC` line. `-ql` renders 854x480 at 15 fps to `media/videos/scene/480p15/Explainer.mp4` plus `Explainer.srt`. `--disable_caching` keeps renders deterministic.

A render that finishes proves the code runs, not that it looks right. Judge success by the exit code and the SYNC lines. A grep for "Error" can match on-screen text.

Fix every SYNC line before reviewing frames. Shorten `run_time`s, use `remaining()` for the last animation, or split the segment's narration and re-narrate it.

## 7. Review loop

```sh
bash "$SKILL/scripts/contact_sheet.sh" media/videos/scene/480p15/Explainer.mp4 review/sheet-1.png 5 4
```

Open the sheet with the Read tool. Then extract full-size frames at every dense moment. The end of each segment is usually the most crowded.

```sh
ffmpeg -v error -y -ss 128 -i media/videos/scene/480p15/Explainer.mp4 -frames:v 1 review/f128.png
```

Check each frame for text overlapping or clipped at the frame edge, labels colliding with arrows or boxes, leftover objects from a previous segment, text too small to read at 480p, empty frames, and whether the frame matches what the narration says at that moment. The per-frame checklist is at the end of [manim-style.md](manim-style.md).

Fix, re-render, and review with a new sheet filename (`sheet-2.png`, `sheet-3.png`). A reused path can show a stale image. Budget about three review rounds. If a layout keeps failing, restructure the state (fewer objects, `arrange`) instead of nudging coordinates.

## 8. Final render, finish, master, verify

```sh
manim -qh --disable_caching scene.py Explainer > review/render-hq.log 2>&1 || { tail -30 review/render-hq.log; false; } &&
! grep '^SYNC' review/render-hq.log &&
python3 "$SKILL/scripts/finish.py" media/videos/scene/1080p60/Explainer.mp4 dns-explainer.mp4 &&
bash "$SKILL/scripts/master.sh" dns-explainer.mp4 &&
bash "$SKILL/scripts/contact_sheet.sh" dns-explainer.mp4 review/final-sheet.png 4 3 &&
bash "$SKILL/scripts/verify.sh" dns-explainer.mp4 review/render-hq.log
```

`-qh` renders 1920x1080 at 60 fps. A failed render or a `SYNC` line stops the block, so nothing goes on with the old film. With a music bed, the `finish.py` line becomes:

```sh
python3 "$SKILL/scripts/finish.py" media/videos/scene/1080p60/Explainer.mp4 dns-explainer.mp4 --music audio/music.mp3
```

Check SYNC again on the HQ log. Segment starts drift up to 0.3 s between the 15 fps draft and the 60 fps final. The `.srt` from the final render is the one that ships.

- `finish.py RENDER.mp4 OUT.mp4 [--music FILE] [--music-db -11]` copies the video stream without re-encoding, encodes audio as AAC 192k, mixes an optional ducked music bed, muxes `RENDER.srt` as a soft `mov_text` track (language `eng`), copies it to `OUT.srt`, writes `+faststart`, and prints the `ffprobe` streams.
- `master.sh VIDEO.mp4 [TARGET_LUFS]` sets integrated loudness to -16 LUFS in place with one static gain and a -2 dBFS limiter, and keeps the subtitle stream. Sam's own `finish.py` had no loudness pass. The skill adds this step so every pipeline meets the same target.
- `verify.sh VIDEO.mp4 [RENDER.log] [TARGET_LUFS]` prints PASS or FAIL for h264 video, AAC audio, audio and video durations within 1.5 s, loudness within 1 LU of -16 LUFS, true peak at or below -1 dBTP, and zero `^SYNC` lines in the log. It exits 1 on any FAIL.

Open `review/final-sheet.png` with the Read tool. Report the output path, duration, resolution, loudness, and anything unverified.

## 9. Music, sound effects and captions

These are optional. [audio.md](audio.md) has the prompts, levels and generation commands.

- **Music bed.** Use an instrumental, calm bed that "sits under narration" and is at least as long as the video. Generate it with `music.py`, then pass `--music audio/music.mp3` to `finish.py`. `finish.py` ducks it under the voice by sidechain compression. The default `--music-db -11` reproduces Sam's mix for a bed `music.py` normalised. [audio.md](audio.md) explains the number and what to do with a raw bed.
- **Section whoosh.** Put about 1.2 s of soft SFX on section titles. Sam's line was `self.add_sound("audio/whoosh.mp3", gain=-8)`. With `sfx.py`'s clips normalised to the narration's loudness, start from his pipeline B level instead, as in `self.add_sound("audio/sfx/soft_whoosh.mp3", gain=-17)` right after the `at()` that lands the title.
- **Captions.** They come from the script's own word timings, so they need no speech-to-text pass and spell names correctly. They ship as a soft `mov_text` track plus a sidecar `.srt`. Do not burn them in unless asked. If asked, keep the bottom 0.8 units of the frame clear and re-encode. The `subtitles` filter needs an ffmpeg built with libass (`brew install ffmpeg-full` has it).

```sh
ffmpeg -v error -y -i dns-explainer.mp4 -vf subtitles=dns-explainer.srt -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p \
  -c:a copy -sn -movflags +faststart dns-explainer-burned.mp4
```

Sam's webhooks build delivered both, one MP4 with burned-in ASS captions and one with the soft track.

## 10. Long videos and parallel chapters

For videos over about 8 minutes, use one `Scene` class per chapter so each re-renders on its own. Render each chapter at `-qh` from the project folder, then join the renders with ffmpeg's concat demuxer:

```sh
printf "file '%s'\n" media/videos/sec_a/1080p60/ChapterA.mp4 media/videos/sec_b/1080p60/ChapterB.mp4 > chapters.txt
ffmpeg -v error -y -f concat -safe 0 -i chapters.txt -c copy review/joined.mp4
```

The concat demuxer resolves each `file` line relative to the list file, not the working directory. Write `chapters.txt` in the project folder, as here, or write absolute paths. A list in `review/` makes ffmpeg look for `review/media/...` and fail.

Each chapter writes its own `.srt`. `finish.py` only reads the `.srt` that sits next to the render it is given, so build `review/joined.srt` yourself by shifting each chapter's cues by the summed durations of the chapters before it. Sam's webhooks build derived captions from the final render's segment map with its own `captions.py` and `chunking.py`. The skill has no script for this.

The webhooks film split the video into five chapter files (`sec_a.py` to `sec_e.py`) over a shared `kit.py` (stage limits and primitives). Sam gave one prompt. A coordinator agent split the work and wrote each worker the same brief. In Claude Code, use it as the prompt for one subagent per chapter, with the chapter's storyboard rows and cue table as its assignment. The coordinator alone owns `kit.py`, `narrated.py`, `script.json`, `audio/` and `storyboard.md`, and narrates before any worker starts.

The webhooks coordinator's worker brief (agent-written). Excerpts, verbatim:

```text
You write only the file(s) named in your assignment, plus scratch under `.amp/in/<x>/` and renders under `media/<x>/`. Do **not** edit `kit.py`, `narrated.py`, `chunking.py`, `script.json`, `audio/`, `storyboard.md`, `cue_table.py`, or another worker's `sec_*.py`. If you need something the kit lacks, write a small helper inside your own file and list it in your report under "kit gaps". Never change narration text.
```

```text
- Every `say(key)` is closed by `done()` before the next `say`. Animations between them must fit the clip. Use `scene.at("word")` to land a reveal on a spoken word and `scene.remaining()` as the run_time budget of the last animation in a clip.
- `at()` waits until that word is spoken (0.2 s early). Cue words and their start times are in the storyboard table. Prefer reveals that land on the cue word. Most animations take 0.6 to 1.4 s. Let the narration carry the pace and hold still while a point lands.
```

```text
build/manim/bin/manim -ql --disable_caching --media_dir media/<x> sec_<x>.py Chapter<X> 2>&1 | tee .amp/in/<x>/render.log | rg "^SEG|^SYNC|^LAYOUT|^STALE|Error|Traceback"
```

When you hand it to a subagent, give it this render command instead. Set `X` and `CLASS` to the worker's chapter, and use `build/manim/bin/manim` for `manim` on NixOS:

```sh
X=a; CLASS=ChapterA
mkdir -p "review/$X"
manim -ql --disable_caching --media_dir "media/$X" "sec_$X.py" "$CLASS" > "review/$X/render.log" 2>&1 || { tail -30 "review/$X/render.log"; false; } &&
! grep '^SYNC' "review/$X/render.log"
```

The `^SEG`, `^LAYOUT` and `^STALE` lines came from the webhooks `kit.py`. The skill's `narrated.py` prints only `SYNC` lines.

The same brief set the stage limits: `x` within ±6.7, `y` from -3.2 to 3.65, text size at least 22, no `Tex` or `MathTex`, one focal point, colours by role.

## 11. Evidence from Sam's films

- A 476-second film had 38 `say`, 57 `at` and one explicit `wait`. Timing comes from the narration, not from hand-placed waits.
- The codemode comparison (6:14) took 32 minutes from prompt to final file with one prompt and one question. The Zig builtins film (7:55) took 71 minutes from one prompt.
- The webhooks film (2:49), with a four-model review and parallel chapter workers, took 9 h 8 min. Parallel chapters bought polish, not speed.
- Sam's Manim films often had no feedback rounds. The agent iterated alone through about three to five draft renders.

Sam's skill credits this prior work:

- [ManimCommunity/manim-voiceover](https://github.com/ManimCommunity/manim-voiceover) for the voiceover block that waits out the clip and the hash-keyed TTS cache. Sam did not use it directly, because its ElevenLabs adapter pins the legacy SDK and needs Whisper for bookmarks. The `/with-timestamps` endpoint gives word times directly.
- [Yusuke710/manim-skill](https://github.com/Yusuke710/manim-skill) for narration before animation, durations from real audio, and frame-level feedback.
- [adithya-s-k/manim_skill](https://github.com/adithya-s-k/manim_skill) for storyboard-first 3b1b composition (progressive reveal, transform don't replace, aha moment).
- [DominikPeters/manim-skill](https://github.com/DominikPeters/manim-skill), [showlab/Code2Video](https://github.com/showlab/Code2Video) and [gqy20/manim-agent](https://github.com/gqy20/manim-agent) for contact-sheet-then-full-frame review and overlap and stale-object checks.
- [mathifylabs/ManimAgentPrompts](https://github.com/mathifylabs/ManimAgentPrompts) and [ShortVideo-AI/manim-video-skill](https://github.com/ShortVideo-AI/manim-video-skill) for one fitted VGroup per visual state and relative positioning over magic coordinates.
- [TIGER-AI-Lab/TheoremExplainAgent](https://github.com/TIGER-AI-Lab/TheoremExplainAgent) for separating render-error repair from visual repair.
