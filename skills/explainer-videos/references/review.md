# Review and iteration

How to check a render, take the user's feedback in rounds, and keep Sam's lessons as rules. The stage gates that call for a review are in [stages.md](stages.md).

## Contents

- [The review loop](#the-review-loop)
- [Contact sheets](#contact-sheets)
- [Full-size frames at dense moments](#full-size-frames-at-dense-moments)
- [Per-frame checklist](#per-frame-checklist)
- [Technical gate with verify.sh](#technical-gate-with-verifysh)
- [Feedback rounds with the user](#feedback-rounds-with-the-user)
- [Steering table](#steering-table)
- [Lessons as rules](#lessons-as-rules)
- [Day-one setup](#day-one-setup)
- [Open gaps](#open-gaps)

## The review loop

A render that finishes proves the code runs, not that it looks right. Review rendered frames, never code.

1. Render a draft with its log in `review/`. For Manim, `manim -ql --disable_caching scene.py Explainer > review/render.log 2>&1 || { tail -30 review/render.log; false; }` prints the log's tail only when the render fails, and still counts as failed. Stop there, because the old film is still in `media/`.
2. Check the log. For Manim, `grep '^SYNC' review/render.log` must print nothing. Judge success by the exit code and `^SYNC` lines, not by grepping for "Error", which also matches on-screen text. For Remotion, a missing cue word makes `cue()` throw, so the render fails loudly.
3. Make a contact sheet under a new filename.
4. Read the sheet with the Read tool.
5. Extract full-size frames at every dense moment and read each one.
6. Check every frame against the [per-frame checklist](#per-frame-checklist).
7. Fix, re-render, and start again at step 1 with the next round number.

Budget about three rounds. If a layout keeps failing, restructure the state (fewer objects, `arrange`) instead of nudging coordinates. Fix render errors and visual defects as separate passes.

## Contact sheets

```sh
bash "$SKILL/scripts/contact_sheet.sh" dns-explainer.mp4 review/sheet-2.png         # 4 x 3, the default
bash "$SKILL/scripts/contact_sheet.sh" dns-explainer.mp4 review/sheet-2.png 5 4     # COLS ROWS
```

- It samples COLS x ROWS evenly spaced frames (default 4 x 3), each 640 px wide, into one grid. Use 5 x 4 on drafts and 4 x 3 for the final check.
- It burns a timestamp into each tile when ffmpeg has `drawtext` (Homebrew's `ffmpeg-full` does). Without it the script warns and the tiles carry no stamps. Tile k, counted from 0, then sits at about k x duration / (COLS x ROWS) seconds.
- Use a new filename every round, such as `sheet-1.png`, `sheet-2.png`, `final-sheet.png`. A reused path can show a stale image. Wait for ffmpeg to exit before reading.
- A sheet is a first pass. Small text and near-collisions hide in 640 px tiles, so always follow it with full-size frames.

## Full-size frames at dense moments

The end of each segment is usually the most crowded frame. Also extract every busy tile on the sheet, every cue-word reveal, and every section summary frame.

```sh
ffmpeg -v error -y -ss 128 -i dns-explainer.mp4 -frames:v 1 review/r2-f128.png
```

Name frames by round and second so later rounds never overwrite or reuse a path. Read each PNG with the Read tool.

Find the dense moments per pipeline:

- **Manim.** Read times off the sheet's stamps and extract around each segment boundary. Drafts are 480p, which is the size the checklist judges legibility at.
- **Remotion.** `src/timeline.json` holds each segment's last frame. Print them in seconds, or render a single frame straight from the composition without encoding a video.

  ```sh
  python3 -c "import json; t=json.load(open('src/timeline.json')); [print(s['key'], round((s['end']-1)/t['fps'], 2)) for s in t['segments']]"
  npx remotion still src/index.ts Film review/r2-frame3840.png --frame=3840
  ```

- **Psychopomp.** `plan frame` and `plan snapshot` accept seconds, percentages, chapter names and `chapter@time`, so a still keeps following its chapter when earlier chapters change length. See [psychopomp.md](psychopomp.md).

Two more checks:

- **Quarter resolution.** For art-style candidates and busy illustrated frames, check the focal object still reads at a quarter of the size.

  ```sh
  ffmpeg -v error -y -i review/r2-f128.png -vf scale=iw/4:-1 review/r2-f128-quarter.png
  ```

- **Before and after.** When fixing a reported defect, extract the frame at that timestamp before you re-render, then the same timestamp after, and compare them. Sam's pipeline B kept before and after frames at matching timestamps in `graphics-preview/`.

## Per-frame checklist

The checklist from Sam's skill:

1. Can every word be read at 480p?
2. Does anything overlap, touch the frame edge, or sit under another object?
3. Is anything on screen that the narration has moved past?
4. Does the frame show what is being said at that timestamp?
5. Is there a single obvious focal point?

The defects his skill names explicitly:

- Text overlapping, or clipped at the frame edge.
- Labels colliding with arrows or boxes.
- Leftover objects from a previous segment. This is the most common defect.
- Text too small to read at 480p.
- Empty frames.
- A frame that does not match the narration at that moment. Look up the words spoken at that time in `audio/timing.json` (seconds, per segment) or `src/timeline.json` (frames).

Additions per pipeline:

- **C.** From Sam's demo brief, check for overlapping text, unreadable UI, and timing drift between voice and visuals. Kinetic text shows no more than 6 words at once. UI is real, never faked.
- **B and D.** The quarter-resolution check above.
- **All.** No frame shows a real person's data, a customer's data or a key. Catch the fixes Sam most often had to ask for before he sees the render: the wrong format (explainer versus product demo), examples aimed at the wrong audience, old branding or logo, labels that undercut the video ("demo data", "prototype"), coming-soon features shown as shipped, one UI element in the wrong place, and sound effects too loud.

## Technical gate with verify.sh

```sh
bash "$SKILL/scripts/verify.sh" dns-explainer.mp4                         # Remotion, Psychopomp, recordings
bash "$SKILL/scripts/verify.sh" dns-explainer.mp4 review/render-hq.log    # Manim, also counts SYNC lines
```

A third argument sets a target other than -16 LUFS. It prints the stream list, then PASS or FAIL per check, and exits 1 on any FAIL.

| Check | Pass |
|---|---|
| Video codec | h264 |
| Audio codec | aac |
| Audio and video durations | within 1.5 s of each other |
| Integrated loudness | within 1 LU of the target (default -16 LUFS) |
| True peak | at or below -1 dBTP |
| RENDER.log, when given | zero `^SYNC` lines |

- Run it after `master.sh`. For Manim, pass the high-quality log, as in `verify.sh dns-explainer.mp4 review/render-hq.log`. For Remotion, `npm run verify`.
- Read the stream list too. Expect 1920x1080, 60 fps for Manim and Psychopomp, 30 fps for Remotion, and a `mov_text` subtitle stream on a Manim film.
- A loudness or peak FAIL means the master step was skipped or ran on a different file. Run `master.sh` on the deliverable and verify again.
- `verify.sh` never looks at pixels. A pass with an unread final contact sheet is not a finished video.
- Sam's Psychopomp run had a stricter QA gate (integrated -18 to -14 LUFS, duration within 0.5 s, Whisper word error at most 3%, caption timing misses at most 5%). See [psychopomp.md](psychopomp.md).

## Feedback rounds with the user

Sam's own count for pipeline B was four rounds before voice and one after SFX. His Manim films often had none. The agent iterated alone through about three to five draft renders, and the Zig and webhooks films needed no revisions from him.

Each round, give the user the render path, the new contact sheet, and what changed since the last round with timestamps.

### Read the feedback before editing

Sam's feedback has a consistent shape. Pull out each part before touching anything.

- **The observed problem, then the constraint.** "far too loud", then "we are wanting the video to be like `<reference>`". Fix the problem in the direction the constraint gives.
- **A concrete reference.** "3b1b style", a named channel, a reference MP4, or the product's real brand. Study the reference before changing anything, and match it rather than your own taste.
- **The scope.** He separates small edits from rewrites ("not the content, just that ..."). A wording fix touches that wording only.
- **A screenshot for layout bugs.** Find the frame it came from, fix the element, and compare before and after at that timestamp.
- **What is settled.** "I am happy with it, we are now just refining." Leave settled parts alone.

### Apply it

1. Change only what the feedback names. When the user's own edits break something nearby, make minimal repairs and list them, as Sam allowed in "you can make minor changes to the script to fix them".
2. For narration changes, edit `script.json` and re-run `narrate.py`. It re-voices only the changed segments. On the scratch voice (`--provider say`) that is free. On a paid voice, run it with `--dry-run`, tell the user the characters, and add `--paid` only after a new yes, because the earlier one doesn't cover the change. Then re-run `timeline.py` (Remotion) or re-render (Manim), because cue words move.
3. Re-render, make a new contact sheet, and extract frames at the timestamps the feedback was about.
4. Reply with what changed, where, and anything you chose not to change and why.
5. A request for "a whole new video" is a new project with its own brief, not a revision.

### Sam's feedback prompts

> It's perfect, but the play button is in the wrong place.

(with a screenshot attached)

> Not quite right, needed to be a product promo/demo…

> I don't want it to have "demo data" or prototype - the video is the demo/prototype

> This is great. Create a whole new video that focus's on `<topic>`, for the broader company. Assume they do not know about `<topic>`. Use the `<topic>` interface colors in the video

> Can we render the video as 4k?

From screen-recording edits:

> This is great! I do not want the left sidebar cut off though, and I want it to pan/zoom in/out, not just cut

> What we have done in this project is good, but we need to achieve parity with the video `<reference>`.MP4

On audio, after the first SFX pass:

> The sfx is far too loud... we are wanting the video to be like `<reference channel URL>`

## Steering table

What Claude gets wrong, and how Sam steers it. Apply the rule without waiting for the steer.

| Failure | Sam's steer | Rule |
|---|---|---|
| Builds before you agree on the content | "Show me the brief before building." "Have a plan before generating." | Show the brief before building and the plan before any generation |
| Generic output | "Keep it specific to this product. If it could be any SaaS launch video, it's not done." Give a named style reference | If the video could be about any product or topic, it is not done |
| Fakes UI or uses stock styling | "Don't fake UI." "Use the app's real colours, fonts and logo from the codebase." | Capture the real app. Take colours, fonts and logo from its code |
| Confuses audience with examples | Name both who watches and whose roles the examples show | Write both audiences into `brief.md` |
| Over-edits when asked for a small change | "not the content, just that ..." | Match the scope of the request exactly |
| Loud, busy sound design | "far too loud" plus a reference channel, then ask for a planned mix | Plan the mix first. Keep effects about 20 dB or more under the voice |
| Labels that undercut the video | "I don't want it to have "demo data" or prototype" | No "demo data", "prototype" or placeholder labels on screen |
| Stops on rate limits or a crash | Paste the same request into a fresh session with the project path, or ask it to "find where it was working and if it had anything salvagable" | Keep `decisions.tsv` so a fresh session can resume |

## Lessons as rules

Each rule comes from a mistake Sam hit.

**Environment and keys.**

1. Run `preflight.sh` on the machine that will render, and listen to the first paid clip before building on it. The first remote Manim render used a robotic eSpeak placeholder because the worker shell could not read the key. Never mix voiced and silent segments.
2. The scripts read `ELEVENLABS_API_KEY`, then `XI_API_KEY`, then `.env.local` or `.env`. Sam's shell had `ELEVEN_API_KEY`, which they ignore. `preflight.sh` flags it.
3. Keep keys in the environment. Never ask for, print or paste one. An early brief once carried a temporary key in the prompt.
4. Install Manim with `nixpkgs#manim` on NixOS, where `pip install manim` fails building pycairo. Use `uv tool install manim` on macOS.
5. Run `manim` from the project folder. `narrated.py` loads `audio/` relative to the working directory.

**Skills.**

6. Install a skill as its complete folder. One installer copied only `SKILL.md` and left out the scripts and references.
7. Quote YAML descriptions. An unquoted colon broke `video-skill` loading.
8. Do not stop at a design package. `video-skill` did, and Sam had to ask again with "Now make it a full video".

**Content.**

9. State "explainer" or "product demo" up front, and ask when the request only names an app or one of its features. An agent built a Manim mechanism explainer when Sam wanted a product promo.
10. Never invent a product name, URL or feature. Say what does not exist yet and ask.

**Paid media.**

11. Plan the mix and get a reference video before generating effects. The first pass was too loud.
12. Never delete the media lock or a cache. One agent regenerated seven cached effects (127 credits) after clearing a lock.
13. Keep generated files out of syncs. A sync step overwrote a fresh reel with stale inputs.

**Review and long runs.**

14. Use a new contact-sheet filename every round. A reused name can show an old image.
15. Keep a decision log on long runs, `decisions.tsv` with `ts, phase, decision, why, evidence, result`. The first Psychopomp attempt died mid-run, and the recovery agent picked up from the work tree.

## Day-one setup

**(inferred from the mistakes above)**

- `preflight.sh` and a free tracer render on the machine that will render, before any creative work. The first paid clip waits for its own gate. Commands are in [stages.md](stages.md#preflight-and-tracer-render).
- The skills installed as complete folders, with descriptions quoted.
- A brief and approval gate, either in the user's `CLAUDE.md` or by following the gates in [stages.md](stages.md#gates).
- A cache for every paid asset, plus a dry-run mode. `narrate.py`, `sfx.py` and `music.py` skip unchanged requests and accept `--dry-run`. What each one keeps is in [audio.md](audio.md).
- A `review/` folder with numbered contact sheets per round.
- The user's brand assets and a style reference in the project before the first render.

## Open gaps

Facts that were never recovered. Do not fill them with guesses attributed to Sam.

1. **Early pipeline B prompts.** Sam's research, script-drafting, storyboard, storyboard-refinement and "art style * 3 versions" prompts were not recovered. Run those stages from the gates in [stages.md](stages.md) and show each result to the user.
2. **Art style selection.** How Sam picks one of three styles is unknown, and there is no evidence he used an image model for style frames. All previews found were rendered by the harness. Render candidates from real components and let the user choose.
3. **ElevenLabs tier and bill.** Neither is known. Do not assume credits. Run `--dry-run` and report billable characters before large generations.
4. **v4 versus multilingual v2.** Sam stated no general preference, though he asks for v4 whenever he names a model. Sam's skill calls v2 the most stable for long-form and v4 more expressive. If the user names no model, pick one and say which.
5. **Client film revisions.** Prompts for two client Manim films, and the v1-to-v2 feedback on another, were not found. The feedback prompts above are the whole record.
6. **Untested setup.** Sam never rendered Psychopomp on a Mac. For this skill, a 9.9 s `--draft` render of an upstream example ran on a Mac at commit `a32d347d`. A full motion-blur render of a long film on a Mac is still untested. Trust `preflight.sh` and a tracer render over any setup note.
7. **video-edit-cli installers.** The install commands are inferred. See [recordings.md](recordings.md).
