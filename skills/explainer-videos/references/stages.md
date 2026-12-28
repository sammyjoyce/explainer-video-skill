# Stages

The stage playbook for pipelines A to D. Each stage gives what happens, how the pipelines differ, the commands, the gate to pass before the next stage, and Sam's own prompts. Pipeline E (editing a recording) follows [recordings.md](recordings.md).

## Contents

- [Conventions](#conventions)
- [Stage order](#stage-order)
- [Gates](#gates)
- [Preflight and tracer render](#preflight-and-tracer-render)
- [Kickoff](#kickoff)
- [Research](#research)
- [Write script](#write-script)
- [Refine script](#refine-script)
- [Fact check](#fact-check)
- [Storyboard](#storyboard)
- [Art style, three versions](#art-style-three-versions)
- [Write the harness](#write-the-harness)
- [First version](#first-version)
- [Feedback rounds](#feedback-rounds)
- [Voice](#voice)
- [Sound effects](#sound-effects)
- [Feedback on audio](#feedback-on-audio)
- [Music](#music)
- [Balance and master](#balance-and-master)
- [Export and delivery](#export-and-delivery)
- [Long runs and recovery](#long-runs-and-recovery)

## Conventions

- Quote blocks are Sam's prompts, verbatim. Typos are kept. Subjects are replaced with `<topic>`, `<client>`, `<scene>`, `<thing>`. Reuse them as steers when the same situation comes up.
- "Use one of the runners" was Amp-only and meant "run this on a remote Amp runner". Drop it in Claude Code.
- **(not recovered)** means the stage happened but Sam's prompt was never found. Never write a prompt and present it as his.
- `$SKILL` is the folder holding the skill. Scripts run in place, as in `python3 "$SKILL/scripts/narrate.py"`.
- Logs, contact sheets and extracted frames go in `review/` in the project.

## Stage order

Sam described his process in his own words when he asked an agent for a making-of video (Oct 29, Amp):

```text
research -> write script -> refine script -> fact check -> storyboard -> refine storyboard -> art style * 3 versions -> write "harness" (react + ffmpeg) -> first version -> feedback -> feedback -> feedback -> feedback -> voice generation -> sfx generation -> feedback -> music generation -> balancing audio
```

That order is pipeline B. The other pipelines reorder it.

| Stage | A. Manim | B. Remotion film | C. Demo | D. Psychopomp |
|---|---|---|---|---|
| Research, script, fact check | Agent does it from a one-line prompt | Script supplied, then fact-checked revision | Brief, then script, both approved | Agent researches, drafts, separate model checks |
| Storyboard | `storyboard.md` table with cue words | `storyboard.md` frame-level, plus `design-spec.md` | Implicit in script beats | Chapter plan in code |
| Art style | Fixed by [manim-style.md](manim-style.md) | Reference lock plus rendered previews | The app's real brand | Pick a Style Kit, render showroom stills |
| Voice | **Before** animation | After the first version (scratch voice first) | Before render | **Before** animation |
| SFX and music | Optional bed and whoosh | Full SFX pass, then score | Light ducked bed | SFX only |

The resulting order for each pipeline:

- **A.** Brief, research, storyboard, `script.json`, fact check, voice, animation, draft render, review rounds, final render, finish, master, verify, deliver. Depth in [manim.md](manim.md).
- **B.** Brief (approved), script (approved), storyboard, art style, harness, first version on the scratch voice, four feedback rounds, voice, SFX, feedback, music, balance, master, verify, deliver. Depth in [remotion-film.md](remotion-film.md).
- **C.** Brief (approved), script (approved), Playwright captures of the real app, voice, Remotion build with a ducked bed, frame-by-frame check, fix, re-render. Depth in [remotion-demo.md](remotion-demo.md).
- **D.** Brief (approved), research, script draft, independent fact check, script (approved), Style Kit and showroom stills, voice and SFX, chapter plan in code, draft render, QA, deliver. Depth in [psychopomp.md](psychopomp.md).

## Gates

Do not start a stage until the gate before it passes. Every paid generation (voice, SFX, music) sits behind a gate. The tracer render is free and needs no key. The first paid clip comes later, at its own gate.

| Before | Gate | Pipelines |
|---|---|---|
| Any project work | `preflight.sh` exits 0. A missing key is only a WARN here. A free tracer render finished on the machine that will render, except where it has no macOS `say` | All |
| Building anything | Pipeline and format (explainer or product demo) stated. `brief.md` written | All |
| Building anything | The user approved the brief | B, C, D |
| Building anything | None beyond the brief. Keep going unless the user asked to see it | A |
| Scene code | Storyboard check passes. One art style picked from rendered frames | A (storyboard only), B, D |
| First paid clip | `preflight.sh` shows the key with no WARN. Every claim traces to a saved source. Wording frozen. `narrate.py --dry-run` reported the billable characters (D uses `PSYCHOPOMP_MEDIA=plan`) | A, B, C, D |
| First paid clip | The user said yes to paid voice, in the request or after seeing the billable characters. A key in the environment is no yes | A, B, C, D |
| First paid clip | The user approved the script | B, C, D |
| First paid clip | The user approved picture and pacing on the scratch cut, where macOS `say` can make one | B |
| Animation | Every segment has a clip with a checked duration. In A the scratch voice is enough for the draft | A, D |
| Each new round | Zero `^SYNC` lines, contact sheet read, dense frames read at full size | All |
| SFX or music generation | A written plan, and the user's yes to what `--dry-run` says it buys | Any that use them |
| Delivery | `verify.sh` exits 0. Final contact sheet read | All |

## Preflight and tracer render

**What happens.** Prove the tools and the render machine work before any creative work, without spending anything. Sam's first remote Manim render shipped a robotic eSpeak placeholder because the worker shell could not see the key. His shell also held `ELEVEN_API_KEY` while the scripts read `ELEVENLABS_API_KEY`. `preflight.sh` catches both without calling the API.

```sh
bash "$SKILL/scripts/preflight.sh" manim        # or remotion, psychopomp, all. Exits 1 on any FAIL
```

A missing key is a WARN, because the tracer and the scratch voice need none. If it is missing, tell the user now, and again before the first paid step.

Tracer for A, in a scratch folder. `assets/script.json` has three short segments. The scratch voice needs macOS `say`.

```sh
mkdir tracer && cd tracer && mkdir review &&
cp "$SKILL/assets/script.json" "$SKILL/assets/manim/scene.py" "$SKILL/scripts/narrated.py" . &&
python3 "$SKILL/scripts/narrate.py" script.json --out audio --provider say &&
manim -ql --disable_caching scene.py Explainer > review/render.log 2>&1 || { tail -30 review/render.log; false; } &&
! grep '^SYNC' review/render.log
```

Tracer for B and C. The starter's npm scripts find the skill at `${EXPLAINER_SKILL:-$HOME/.claude/skills/explainer-videos}`, so export `EXPLAINER_SKILL` if it lives elsewhere.

```sh
mkdir tracer && cd tracer && mkdir review &&
cp -R "$SKILL/assets/remotion/." . && cp "$SKILL/assets/script.json" . &&
npm install &&
npm run voice:scratch && npm run timeline && npm run typecheck && npm run render
```

Tracer for D is Psychopomp's hello render in [psychopomp.md](psychopomp.md). It has no narration. Pipeline E has no render to trace. Run `video-edit-cli doctor --workflow base` from [recordings.md](recordings.md) instead.

When each pipeline makes its first paid clip:

| Pipeline | First paid clip |
|---|---|
| A | The real narration, after the fact check and the user's yes to paid voice. Until then the scratch voice carries the draft |
| B | Only after the user approves the scratch cut and the spending. Everything before it runs on the scratch voice |
| C | After the user approves the script (step 2 of the brief) and the spending |
| D | After the user approves the script and the spending. Before that, `PSYCHOPOMP_MEDIA=draft` runs the film crate on free stand-ins |
| E | None. Nothing is narrated |

**Gate.** Preflight exits 0. The tracer MP4 exists and plays, with zero `SYNC` lines for Manim. Fix the environment now, not mid-film. Without macOS `say`, A, B and C have no free voice, so their tracer waits for the first paid clip.

## Kickoff

**What happens.** Read the request and settle the format first (explainer or product demo). When the request only names an app or one of its features, ask and stop there, as [SKILL.md](../SKILL.md#pick-the-pipeline) says. Otherwise name the format without asking. Then pick the pipeline. One agent built a Manim mechanism explainer when Sam wanted a product promo. Then write `brief.md`.

**Per pipeline.**

- **A.** Most Manim films started from one line. The agent then did research, script, storyboard, voice, animation, review and finishing on its own. Sam made no revisions on the Zig and webhooks films. The agents iterated alone through five draft renders (Zig) or a four-model review and chapter workers (webhooks).
- **B.** Starts from a supplied script. See [Write script](#write-script).
- **C.** Starts from Sam's product-demo brief, quoted under [Write the harness](#write-the-harness). Its numbered steps are its gates.
- **D.** Starts from one message.

**Gate.** Pipeline and format stated, with the reason. `brief.md` exists. In B, C and D, the user approved it. In A, keep going unless the user asked to see it. If the request names a product, URL or feature that does not exist yet, ask. One demo brief asked for a product name and URL that did not exist.

**Sam's kickoff prompts, pipeline A.**

> Create a 3b1b style video explainer on the differences (and similarities) between these two codemode implementations. Use my ElevenLabs API key for audio narration. Use one of the runners
> `<link to repo 1>`
> `<link to repo 2>`

> Create an explainer video explaining web hooks

> Create a video explaining zig 0.17.0 built in's and the commonly used built ins

> Create a 3b1b style video explainer for executives about how the system works. Use my ElevenLabs API key for audio narration

> Create a 3b1b style video explainer on the tools the agent has in `<topic>`. Use my ElevenLabs API key from the system secrets for audio narration (Use the v4 models)

**Sam's kickoff, pipeline D.** One message named the subject, asked for a Psychopomp explainer with ElevenLabs v4 voice-over and generated sound effects, and asked for writing aimed at an intelligent but low-context audience.

The first D run crashed before generating media. A recovery session finished the film after three more prompts from Sam. In substance they said to finish it on the render box, use the Archer v4 voice, and Taildrop the result. This file already quotes three prompts that fit:

- Render box. "can you complete the work, using `<render box>` for rendering as needed", under [Write the harness](#write-the-harness) **(match inferred)**.
- Voice. "use Archer (v4) for the voice when generating", under [Voice](#voice) **(match inferred)**.
- Delivery. One of the two Taildrop prompts under [Export and delivery](#export-and-delivery) **(match inferred)**.

The agent did the research, script, fact check, art direction, voice, effects and QA itself.

## Research

**What happens.** Gather sources and save every one in the project. Sam's skill says "Every claim on screen should trace to something you read."

- Code topics. Sparse-clone into `src/` and read the source, not just READMEs.
- Docs. Fetch with web tools or `curl` and save under `research/`. The webhooks film kept six reference files.
- Language or tool topics. Compile every example on the pinned version and save the real error output, as the Zig film did.
- Heavy fact work. Cache every source as a numbered text file. The Psychopomp run used small fetch scripts (DuckDuckGo HTML search, `urlopen`, PDF text extraction).

**Per pipeline.** A and D research from the kickoff. C reads the codebase and README and ends in a brief shown to the user. B's research prompts were not recovered.

**Files out.** `brief.md` with the audience, the one question, the misconception, the central visual metaphor, the "aha", and the target length at about 150 spoken words per minute. `research/` or `src/`. For heavy fact work, `facts.md` and `claims.md`.

**Gate.** Every claim you plan to show traces to a file you saved. In B, C and D, the user approved the brief.

**Sam's prompts.** From the product-demo brief (full text under [Write the harness](#write-the-harness)):

> Read the codebase and README, then write a short brief: who it's for, the one problem it solves, and the 3 features that best show it. Show me the brief before building.

Another research steer:

> Tell it to explore `<work folder>` for more information

When building the Manim skill itself:

> I want to make an amp skill for this. Search on GitHub to see if there are any similar or for use as prior work. Use one of the runners

## Write script

**What happens.** Write narration for the ear, split into short segments.

**Per pipeline.**

- **A.** `script.json` with ordered segments, one visual thought each, 1 to 4 sentences. Start from `$SKILL/assets/script.json`.
- **B.** `script.md` in five parts. Hook about 10%, Intro 10%, Content 60%, Summary 15%, Outro 5%. Sam supplied `script.md`. Who drafted it was not recovered. Split it into `script.json` segments for `narrate.py`. Sam's film had 104 beats.
- **C.** A hook under 8 words, the problem in one sentence, three feature beats of 5 to 8 seconds, and a closing line with the product name and URL.
- **D.** Chapter text in a Rust table. See [psychopomp.md](psychopomp.md).

**Rules.** Read it aloud. Spell out symbols ("five minute timeout"), avoid parentheses and slashes, and spell names phonetically if the voice gets them wrong. A cue word that triggers a reveal appears exactly once in its segment. Short segments make a fix cost seconds of re-recording, not minutes.

**Gate.** Script read aloud once. Cue words unique per segment. For C, the user approved the script.

**Sam's prompts.**

> Write a script: a hook line (under 8 words), the problem in one sentence, three feature beats of 5–8 seconds each, and a closing line with the product name and URL.

> create an explainer video starting from the script in @script.md

The second prompt is pipeline B with `video-skill` loaded.

## Refine script

**What happens.** A second model reviews the script. The user may edit it by hand. The agent then regenerates from the edits. "Oracle" was a CLI that sent files to GPT Pro for a second opinion. Any strong second model works, such as a subagent on a different model family.

**Commands.** `narrate.py` re-voices only segments whose text, voice, model or settings changed. Timings must then be redone because cue words move. `timeline.py` refuses to run while `timing.json` text differs from `script.json`.

```sh
python3 "$SKILL/scripts/narrate.py" script.json --out audio --dry-run    # lists only the changed segments
python3 "$SKILL/scripts/narrate.py" script.json --out audio --provider say    # free while the wording still changes
npm run voice:scratch && npm run timeline                             # Remotion, instead of the line above
```

**Gate.** Changes stay inside what the user asked for. Timings redone. A wording fix changes wording only.

**Sam's prompts.**

> This is great! Have the oracle review the script and make any fixes/adjustments. Something we need to ensure is that we prioritise the `<topic>` use case higher. I am happy with it, we are now just refining

> This is great! I want to manually edit the script slightly, can you open it for me in the files, or give me the link

> Ok, I've made same edits and need you to generate the next iteration based on it. If there are things that my edits made problematic, you can make minor changes to the script to fix them. Redo timing, and redo all branding to use the current brand

After a render, a surgical wording fix:

> `<scene>` this is great! just remove the referce to `<thing>` - not the content, just that "`<phrase>`"

## Fact check

**Sam's prompt.** (not recovered) beyond the Oracle review under [Refine script](#refine-script).

**What his agents did.**

- Webhooks (A). A four-model panel (Claude Fable 5.1, GPT-6.1 Sol, Claude Opus 5.5, GPT-6 Astra) reviewed the brief, script and storyboard before any voice was generated.
- Psychopomp (D). A separate model reviewed the draft sentence by sentence against the cached sources. After the revision, a second review resolved 110 of 110 quoted fragments to their cited lines. A final audit checked the shipped video.
- Zig (A). Compiled every on-screen example and expected error.

**Files out.** `claims.md` (each claim with its source line), `script-review.md`, and `claims-and-sources.md` shipped beside the video.

**Gate.** No claim without a source. Then freeze the wording. This is the gate before paid voice. Run `narrate.py --dry-run` to see the billable characters first. The webhooks worker froze its script when it saw only 4,754 characters left on the plan.

## Storyboard

**Sam's prompt.** (not recovered) The agents wrote it from the kickoff, or `video-skill` did in pipeline B. Refine storyboard is also **(not recovered)**.

**Per pipeline.**

- **A.** `storyboard.md` with one row per segment and the columns `key | narration | what changes on screen | persistent objects | cue words`. Sam's longest has 31 rows.
- **B.** `storyboard.md` with 37 shots, frame timing, visual layers, animation intent and narration sync points, plus `design-spec.md` and `PROGRESS.md`.
- **C.** Implicit in the script beats.
- **D.** A chapter plan in code.

**Gate.** Every segment changes something on screen. Objects are introduced once and transformed, not replaced. Comparisons get one difference per card or beat.

## Art style, three versions

**Sam's prompt for a video.** (not recovered) Sam lists "art style * 3 versions" in his own description of pipeline B, but the exchange was not found. How he picks one is unknown.

**Closest evidence.** For a separate drawing engine, Sam pasted an agent-drafted brief (not his words) that asked for three contrasting styles: pencil with construction lines, flat ink, and one pixel or screen effect, each rendered by the engine. The previews found for pipelines B and D were rendered by the harness, not by an image model.

**Per pipeline.**

- **A.** No stage. [manim-style.md](manim-style.md) fixes the look.
- **B.** `GRAPHICS-ART-DIRECTION.md` with a "reference lock" on one named Kurzgesagt piece. It lists the traits to keep (layered environments, three related tones per material, warm light against cool shadow, expressive characters) and a decision ledger mapping each choice to its source and constraint. Secondary references came from the Refero style library. `graphics-preview/` holds stills and a preview reel rendered from the real Remotion components, plus before and after frames at matching timestamps.
- **C.** No stage. Use the app's real colours, fonts and logo from the codebase.
- **D.** The agent picked the editorial kit (warm paper, serif) over the dark explainer look, rendered a "showroom" of the drawing kit, and checked a contact sheet and full-size stills.

**How to run it.** Render three contrasting candidates from the real harness components, not mock-ups. Show them to the user as full-resolution frames and record the choice in the art-direction file.

**Gate.** Candidates judged as rendered frames at the real resolution, plus a quarter-resolution check that the focal object still reads. One style chosen and written down before scene work. Commands for both checks are in [review.md](review.md).

## Write the harness

**What happens.** Build the project that turns script and timings into frames.

- **A.** Copy `narrated.py` and `$SKILL/assets/manim/scene.py` next to `script.json`. Use one `NarratedScene` class for the video, or one per chapter for videos over about 8 minutes. Long films can split chapters across subagents with the webhooks coordinator's worker brief (agent-written). Excerpts, verbatim, are in [manim.md](manim.md).
- **B and C.** Copy the Remotion starter from `$SKILL/assets/remotion/`. Scenes key off segment keys in `src/timeline.json`. See [remotion-film.md](remotion-film.md) and [remotion-demo.md](remotion-demo.md).
- **D.** One Rust Scene Program per film. See [psychopomp.md](psychopomp.md).

`video-skill` stops at a design package (`script.md`, `storyboard.md`, `design-spec.md`, `PROGRESS.md`), and Sam had to ask a second time for the build. Do not stop at design unless the user asked for design only.

**Gate.** A tracer render runs end to end on the target machine with the real project layout.

**Sam's prompts.**

> Great! Now make it a full video, using command line tools, and eleven labs v4 voice for narration (key is on my path). Use whatever you need via nix if not already available

> can you complete the work, using `<render box>` for rendering as needed

The product-demo brief Sam sent, verbatim. It is the most reusable prompt in this file. Treat each numbered step as a gate.

> Make a 30–45 second product launch video for this feature using Remotion.
>
> 1. Read the codebase and README, then write a short brief: who it's for, the one problem it solves, and the 3 features that best show it. Show me the brief before building.
> 2. Write a script: a hook line (under 8 words), the problem in one sentence, three feature beats of 5–8 seconds each, and a closing line with the product name and URL.
> 3. Build it as a Remotion project in /demo-video, 1920x1080, 30fps:
>    - Use the app's real colours, fonts and logo from the codebase. No generic gradients or stock-looking styles.
>    - For each feature beat, show real UI: run the app locally and capture screenshots or short screen recordings with Playwright, then animate them (zoom into the key element, smooth cursor movement, subtle motion). Don't fake UI.
>    - Kinetic text for the hook and the closing line, with tight timing and no more than 6 words on screen at once.
>    - Captions burned in.
> 4. Add voiceover from the script with ElevenLabs (API key in ELEVENLABS_API_KEY), and a light music bed under it that ducks during speech.
> 5. Check the render frame by frame for overlapping text, unreadable UI, and timing drift between voice and visuals, then fix and re-render.
>
> Keep it specific to this product. If it could be any SaaS launch video, it's not done.

## First version

**What happens.** Render the whole film cheaply, then review picture and pacing with [review.md](review.md).

**A.** Draft at 480p15.

```sh
manim -ql --disable_caching scene.py Explainer > review/render.log 2>&1 || { tail -30 review/render.log; false; } &&
! grep '^SYNC' review/render.log &&
bash "$SKILL/scripts/contact_sheet.sh" media/videos/scene/480p15/Explainer.mp4 review/sheet-1.png 5 4
```

**B.** Scratch voice. Sam's `npm run scratch` rendered the whole film with the macOS `say` voice Karen (en-AU), with word times spread by character count, so picture and pacing were reviewed for free before paying for a voice. With the starter:

```sh
python3 "$SKILL/scripts/narrate.py" script.json --out public/audio --provider say --say-voice Karen
npm run timeline && npm run render
bash "$SKILL/scripts/contact_sheet.sh" out/film.mp4 review/sheet-1.png 5 4
```

`npm run voice:scratch` does the same with the system's default voice. A missing cue word makes `cue()` throw, so a script edit breaks the render instead of silently mistiming a reveal.

**C.** The real voice already exists. Render and review.

**D.** A `--draft` render is a 1-sample timing pass. See [psychopomp.md](psychopomp.md).

**Gate.** Zero `SYNC` lines in the log. Contact sheet read. Dense frames read at full size.

## Feedback rounds

**What happens.** Show the user the render, take feedback, fix, re-render, and review again. Sam's own count for pipeline B was four rounds before voice and one after SFX. His Manim films often had none, and the agent iterated alone through about three to five draft renders.

**Gate.** In B, the user approves picture and pacing before any paid voice. Without a user in the loop, the agent's own review loop must pass.

Sam's feedback prompts, verbatim, how to read them, and how to apply them are in [review.md](review.md#feedback-rounds-with-the-user).

## Voice

**What happens.** Generate the real narration per segment, with word timings from `/with-timestamps`.

**Per pipeline.** A before the final animation, after the user's yes to paid voice. B after the picture is approved on the scratch voice. C after the script is approved, before render. D after the script is approved, before animation.

```sh
python3 "$SKILL/scripts/narrate.py" --list-voices
python3 "$SKILL/scripts/narrate.py" script.json --out audio --dry-run       # billable characters, no API calls
```

Tell the user what it lists and stop. Only after their yes to that:

```sh
python3 "$SKILL/scripts/narrate.py" script.json --out audio --paid          # after the yes. Remotion: --out public/audio, then npm run timeline
```

A retake is bought again, so the user's yes has to cover it too:

```sh
python3 "$SKILL/scripts/narrate.py" script.json --out audio --redo intro2 --paid    # re-take one segment
```

D runs `PSYCHOPOMP_MEDIA=plan` first. See [psychopomp.md](psychopomp.md). Models, voices and settings per pipeline are in [audio.md](audio.md). Sam asks for v4 whenever he names a model. `narrate.py` defaults to `eleven_multilingual_v2` when `script.json` names none.

**Gate.** Listen to the clips, or at least check durations, before building on them. A and D animate on them, and B re-times its approved cut to them. Durations come from the audio (`timing.json`, `ffprobe`), never from word counts. Every segment is voiced. Never mix voiced and silent segments.

**Sam's prompts.**

> There should be an api key available now
> Use eleven_v4 to generate the voice

> Use an Australia (v4) voice this time

> use Archer (v4) for the voice when generating

## Sound effects

**What happens.** Plan the cues, generate the clips, normalise them, and place them.

**Per pipeline.** A has an optional soft section whoosh of about 1.2 s at section titles, placed with `self.add_sound("audio/sfx/soft_whoosh.mp3", gain=-17)` right after the `at()` that lands the title. Sam's line used `gain=-8`, his level for a raw, unnormalised clip. `sfx.py` normalises clips to the narration's loudness, so start at -17. B has a full SFX pass. C has none. D has SFX and no music.

First ask what it would buy:

```sh
python3 "$SKILL/scripts/sfx.py" sfx.json --out audio/sfx --dry-run
```

Tell the user what it lists and stop. Only after their yes to that:

```sh
python3 "$SKILL/scripts/sfx.py" sfx.json --out audio/sfx --paid            # Remotion: --out public/sfx
```

Clips come out at `--target` LUFS (default -23), so a placement level is dB relative to the voice. Prompts, levels and placement are in [audio.md](audio.md).

**Files out.** `<out>/raw/<name>.mp3` as generated, `<out>/<name>.mp3` normalised, `<out>/manifest.json`. Sam's B project had the same split (`public/sfx/raw/`, `public/sfx/`, `sfx-manifest.json`) plus cue placements in `sfx.ts`.

**Gate.** A written mix plan and a reference video before generating. Sam's first SFX pass was far too loud. In his final mix, accents sat a median 24 dB under the voice's peaks and never came within 6 dB of the voice while it spoke.

**Sam's prompt.**

> This is great! But it needs sound effects. see https://github.com/elevenlabs/skills/tree/main/sound-effects and include them in a new generated video and sebd to `<device>` again

## Feedback on audio

> The sfx is far too loud... we are wanting the video to be like `<reference channel URL>`

The reference was Kurzgesagt. The agent moved effects from a median of 9.5 dB under the voice to 22.5 dB under, with fewer hits and lower beds.

**Gate.** Re-measure effect levels against the voice after every change. Method in [audio.md](audio.md).

## Music

**What happens.** Plan the score, show the plan, then generate once.

**Per pipeline.** A has an optional bed that `finish.py` ducks, 11 dB under the voice by default. B has a chapter-aware score from one composition plan with a chunk per chapter, ducked by `assets/remotion/src/duck.ts`. C has a light bed that ducks during speech. D has none.

First ask what it would buy:

```sh
python3 "$SKILL/scripts/music.py" music.json --out audio/music.mp3 --dry-run
```

Tell the user what it lists and stop. Only after their yes to that:

```sh
python3 "$SKILL/scripts/music.py" music.json --out audio/music.mp3 --paid  # Remotion: write under public/ and set MUSIC in src/Film.tsx
```

**Files out.** `<stem>.raw.mp3`, `<stem>.gen.json` (request and hash) and the normalised file. Sam's B project kept `public/music/raw/score.mp3`, `score.mp3` at -23 LUFS, and `score.json` (plan, detected key, vocal check).

**Gate.** The plan is shown and approved before generating. Sam approved the agent's mix plan before generation. The score has no vocals (check method in [audio.md](audio.md)).

**Sam's prompt.**

> Yes, do that now. See https://github.com/elevenlabs/skills/tree/main/music for more
>
> Have a plan before generating. We can reorder, and change levels of sfx etc. I want it to be polished, so the ambient music and sfx need to be tight and tidy

## Balance and master

**Sam's prompt.** Covered by the two prompts above. Settings and ducking constants are in [audio.md](audio.md).

**What happens.** Mix voice, effects and music, then bring the file to -16 LUFS. Sam's Manim films had no loudness pass. The skill masters every pipeline so `verify.sh` passes. `master.sh` applies one static gain and a -2 dBFS limiter, which keeps the music's ducking intact and copies subtitle streams.

**A.**

```sh
manim -qh --disable_caching scene.py Explainer > review/render-hq.log 2>&1 || { tail -30 review/render-hq.log; false; } &&
! grep '^SYNC' review/render-hq.log &&
python3 "$SKILL/scripts/finish.py" media/videos/scene/1080p60/Explainer.mp4 dns-explainer.mp4 &&
bash "$SKILL/scripts/master.sh" dns-explainer.mp4
```

With a music bed, add `--music audio/music.mp3` to the `finish.py` line.

**B and C.** `npm run render && npm run master`.

**D.** Psychopomp mixes inside its own pipeline. See [psychopomp.md](psychopomp.md).

**Gate.** Integrated loudness around -16 LUFS, true peak below -1 dBTP, no clipping, and music audibly lower under speech than in pauses. `verify.sh` checks all but the ducking. Listen for that, or measure it with [audio.md](audio.md).

## Export and delivery

**What happens.** Run the technical gate, read a final contact sheet, deliver, and report.

```sh
bash "$SKILL/scripts/verify.sh" dns-explainer.mp4 review/render-hq.log          # Remotion: npm run verify
bash "$SKILL/scripts/contact_sheet.sh" dns-explainer.mp4 review/final-sheet.png 4 3
```

Taildrop from the command line is `tailscale file cp <file>.mp4 <device>:`. Sam's Psychopomp delivery also shipped the `.srt`, a transcript, `claims-and-sources.md` and QA stills, and compared SHA-256 hashes after copying.

Report the output path, duration, resolution, loudness, and anything unverified.

**Gate.** `verify.sh` exits 0 and the final sheet was read. Sam's delivery prompts say "when it's done and verified".

**Sam's prompts.**

> Either airdrop it, or use taildrop to send it to my phone when it's done and verified

> when its ready, taildrop it to my phone (`<device>`)

> Upload the video to my youtube

> You decide title, make it unlisted, use browser or api, i dont care

> Draft a message to go with the video to post in the `<channel>` slack channel

The making-of short, as an example of a tight brief:

> Create a tldr video explaining how this `<topic>` video was made with agents... it was roughly
> research -> write script -> refine script -> fact check -> storyboard -> refine storyboard -> art style * 3 versions -> write "harness" (react + ffmpeg) -> first version -> feedback -> feedback -> feedback -> feedback -> voice generation -> sfx generation -> feedback -> music generation -> balancing audio
> Max 40 seconds long

## Long runs and recovery

- Keep a decision log on long runs, `decisions.tsv` with the columns `ts, phase, decision, why, evidence, result`. The first Psychopomp attempt died mid-run. The recovery agent found the work tree and carried on.
- When a run stops on a rate limit or a crash, Sam pasted the same request into a fresh session with the project path, or asked the agent to "find where it was working and if it had anything salvagable".
- Never delete a media lock or a cache. In the Psychopomp run, an agent regenerated seven cached effects (127 credits) after clearing a lock.
- Keep generated files out of syncs. A sync step once overwrote a fresh reel with stale inputs.
