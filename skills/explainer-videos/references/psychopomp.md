# Psychopomp (pipeline D)

Motion graphics with a crafted look and 60 fps motion blur, written as a small Rust "Scene Program" per film. Use it for an editorial piece, a kinetic poster or a product showcase. Sam made one film with it, 5:47 at 1920x1080 and 60 fps, with captions drawn in frame plus an `.srt`. The look was warm editorial paper, serif headings and one teal accent. It took 2 h 8 min from go-ahead to delivery, after a crashed first attempt.

The scene program compiles in under a second into a JSON plan or reel. A separate renderer draws every frame on `wgpu` with motion blur and pipes RGBA into ffmpeg. Narration and sound effects are declared in Rust, generated once, and locked in a content-addressed cache.

Psychopomp is early. Its README calls it "an early, thoroughly vibe-coded prototype". The commands below come from its README and `AGENTS.md`. The install, crate and review steps were checked on a Mac at upstream commit `a32d347d` (2026-11-02). A copied example crate compiled, `PSYCHOPOMP_MEDIA=plan` and `draft` ran, `plan validate` and `plan check` passed, `plan snapshot` wrote stills, and a 9.9 s `--draft` render came out at 1920x1080 and 60 fps. Paid generation and a full motion-blur render were not run for this skill. The repo ships its own skills, `psychopomp` and `explainer-motion`, which document the Scene Program API. Load them, and follow them for the API where they differ from this file. For money this file and rule 5 in SKILL.md always win, whatever a command there looks like: `PSYCHOPOMP_MEDIA=plan` or `draft` stands in front of every film's `cargo run`, and `apply` only after the user's yes.

## Contents

- Install
- Kickoff and stages
- Film layout
- Create the film crate
- Style Kits and the showroom
- Narration and sound effects
- Timing
- Commands
- Which of the skill's scripts apply
- QA and delivery
- Gotchas

## Install

| Tool | Version | Needed for |
|---|---|---|
| Rust, Cargo | 1.99.1, 1.99.0 (edition 2024) | Everything |
| Bun | 1.3.11 to 1.4.4 | `scripts/sheet.ts` only |
| ffmpeg | 9.x with `libx264` | The encode |
| A GPU | Metal on macOS, Vulkan on Linux | The renderer |
| ElevenLabs | Paid | Narration and effects. Key in `ELEVENLABS_API_KEY` |

The README says it was tested on macOS with Metal. Sam rendered on a Linux box with a Vulkan GPU because his Mac was busy. Fonts ship with Psychopomp: Instrument Serif, Instrument Sans, CommitMono, Anton and Archivo Black.

Psychopomp and its Rune dependency are public on GitHub (`kitlangton/psychopomp`, `anomalyco/rune`). Sam's film pinned Rune at revision `ad605f9c`.

```sh
bash "$SKILL/scripts/preflight.sh" psychopomp
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh     # Rust toolchain
. "$HOME/.cargo/env"
brew install oven-sh/bun/bun                                        # only for scripts/sheet.ts
git clone https://github.com/kitlangton/psychopomp && cd psychopomp &&
git checkout a32d347d5bf5d901cc66c738ed126b62411072bb &&
cargo run -p psychopomp-hello --bin psychopomp-hello &&
cargo run --release -- plan render target/hello.json output/hello.mp4 --theme neutral &&
bun scripts/sheet.ts target/hello.json 0.5,1.5,2.7 --theme neutral --shutter   # stills without encoding
```

The commit is the one this file was checked against. The last three commands are the README's tracer. Run them on the machine that will render before any creative work.

The checkout brings its two skills along. Link them for Claude Code from inside it, so that they stay at the pinned commit. The README's `npx skills add` would fetch whatever is newest:

```sh
mkdir -p .claude && ln -s ../.agents/skills .claude/skills
```

## Kickoff and stages

Sam started the film with one message. It named the subject, asked for a Psychopomp explainer with ElevenLabs v4 voice-over and generated sound effects, and asked for writing aimed at an intelligent but low-context audience. The first run crashed before generating any media. A recovery session finished the film with three more prompts from Sam: finish it on the render box, use the Archer v4 voice, and Taildrop the result. This prompt most likely set "Archer", a calm British voice, for this film **(inferred)**:

> use Archer (v4) for the voice when generating

The agent did the rest itself:

| Stage | What the agent did |
|---|---|
| Research | Small fetch scripts (DuckDuckGo HTML search, `urlopen`, PDF text extraction), every source cached as a numbered text file |
| Script | Chapter text in a Rust table |
| Fact check | A separate model reviewed the draft sentence by sentence against the cached sources. After the revision, a second review resolved 110 of 110 quoted fragments to their cited lines. A final audit checked the shipped video |
| Art style | Picked the editorial kit over the dark explainer look, rendered the kit's showroom, checked a contact sheet and full-size stills |
| Voice | Generated before animation. Beats find their spoken phrases in it |
| Sound effects | Three soft effects. No music |

Sam let the agent run every stage itself. With this skill, show the brief and wait for approval before building, and get the script and the spending approved before the first paid clip. Until then, `PSYCHOPOMP_MEDIA=draft` runs the film crate on free stand-ins. Animate on the real clips, because the stand-ins have different timing. Stage prompts and gates are in [stages.md](stages.md).

## Film layout

Sam's film was two crates inside the Psychopomp workspace:

```text
psychopomp/
  AGENTS.md  README.md  Cargo.toml  .agents/skills/{psychopomp,explainer-motion}/
  crates/  psychopomp/  psychopomp-media/  psychopomp-render/  psychopomp-studio/
  scenes/
    <film>-narration/   Cargo.toml  media.lock.json  media/  transcript.md  src/{lib.rs,main.rs}
    <film>/             Cargo.toml  README.md  media.lock.json  media/  <film>.reel.json  captions.srt
                        review.sh  film-review.sh
                        src/  lib.rs (style kit)  frame.rs (timing)  captions.rs  text.rs  <art modules>.rs
                              chapters/{mod.rs, intro.rs, ... close.rs}   bin/{film.rs, showroom.rs}
```

Sam's narration crate generated the media, and the film crate needed its own copy of `media/` and `media.lock.json`, because plan asset paths are relative to the crate. Build a new film as one crate instead, as the next section does.

## Create the film crate

Psychopomp's workspace `Cargo.toml` has `members = ["crates/*", "scenes/*"]`, so any folder under `scenes/` with a `Cargo.toml` joins the workspace with no registration. Its `AGENTS.md` also asks for an entry in `verify.json`, which only its `verify` commands read. A film needs none.

Start from `scenes/generated-media`. It is the upstream example that declares ElevenLabs speech and a sound effect through `psychopomp-media` (the media cache and `media.lock.json` Sam's film used) and writes a plan. Copy its `Cargo.toml` and `src/` only. Its `media/` and `media.lock.json` hold the example's own clips. From the checkout:

```sh
FILM=dns-film
mkdir "scenes/$FILM" &&
cp -R scenes/generated-media/Cargo.toml scenes/generated-media/src "scenes/$FILM/" &&
sed -i.bak "s/generated-media/$FILM/g" "scenes/$FILM/Cargo.toml" "scenes/$FILM/src/main.rs" &&
rm "scenes/$FILM/Cargo.toml.bak" "scenes/$FILM/src/main.rs.bak" &&
PSYCHOPOMP_MEDIA=draft cargo run -p "psychopomp-$FILM" &&
cargo run --release -- plan validate "scenes/$FILM/$FILM.plan.json"
```

The block stops when the folder is already there, so it never replaces a film. The `sed` renames the package to `psychopomp-dns-film`, the plan file to `dns-film.plan.json` and the plan id. `PSYCHOPOMP_MEDIA=draft` voices every line with macOS `say` stand-ins, so the copy runs with no key and no cost. At `a32d347d` the copy compiled in about 11 s, the draft wrote a 9.9 s plan, and `plan validate` reported it valid. If a later commit has no `scenes/generated-media`, check out `a32d347d` or copy another scene whose `Cargo.toml` depends on `psychopomp-media`.

Then replace the example's voices, lines and choreography in `src/main.rs` with the film's. Keep `Media::open`, the `media.say` and `media.sfx` declarations, `media.finish()` and the file write. For a film with chapters, write a `ReelPlan` with one `ReelSegmentPlan` per chapter to `$FILM.reel.json`, as `scenes/amdahl/src/main.rs` does. The repo's `psychopomp` skill documents the reel workflow.

## Style Kits and the showroom

Start from a Style Kit and override fields. The repo skill's kit table:

| Brief | Kit | Canvas | Palette | Type |
|---|---|---|---|---|
| PR, bug, architecture explainer | `kit::explainer` | 1920x1080 | Clear Neutral (`--theme neutral`) | CommitMono |
| essay, story, quiet announcement | `kit::editorial` | 1920x1080 | warm paper, carbon ink, one vermilion | Instrument Serif over Instrument Sans |
| social poster, title card, quote | `kit::kinetic_poster` | 1080x1920 | chalk, ink, one signal orange | Anton stacks over Instrument Sans |
| product launch, feature reveal | `kit::product_showcase` | 1920x1080 | daylight glass, white-to-sky ground | Archivo Black over Instrument Sans |

Sam's film used the editorial kit with a teal accent:

```rust
pub fn kit() -> StyleKit {
    let mut kit = editorial::kit();
    kit.name = "<film>";
    kit.palette = Some(PalettePlan {
        accent: [43, 122, 120],
        ..PalettePlan::paper()
    });
    kit.ground = Some(Paint::radial_hex([0.5, 0.45], 0.95, "#FBF8F2", "#EFE8DC"));
    kit.post.vignette = 0.05;
    kit.post.grain = 0.012;
    kit
}
```

The art-style stage here is the showroom. `bin/showroom.rs` renders the kit's drawing pieces. Render it, look at a contact sheet and full-size stills with the Read tool, and pick the kit and accent from rendered frames. Every preview found for this pipeline was rendered by Psychopomp, not an image model.

## Narration and sound effects

Narration lives in its own crate. Sam's voice declaration, verbatim with the voice ID removed:

```rust
/// Performance direction for `eleven_v4`. It is billed but never spoken.
const DIRECTION: &str = "[calm, warm, clear]";

pub fn narrator() -> Voice {
    Voice::eleven("<your voice id>")
        .v4()
        .stability(0.5)
        .similarity(0.75)
        .language("en")
        .seed(1117)
}
```

His three effects, verbatim:

```rust
    SoundEffect {
        id: "chime",
        prompt: "A single soft, warm marimba note struck with a felt mallet. Short, calm and round, with a brief natural decay. No voice, no other instruments.",
        seconds: 1.5,
    },
    SoundEffect {
        id: "settle",
        prompt: "A single very soft, low felt thump, like a book placed gently on a wooden table. Dry and short. No voice, no music.",
        seconds: 0.6,
    },
    SoundEffect {
        id: "sweep",
        prompt: "A gentle, slow airy whoosh, like a page turning in a quiet room. Soft and brief. No voice, no music.",
        seconds: 1.2,
    },
```

Narration came out as `mp3_44100_192`. Per clip, the film ran `loudnorm=I=-16:TP=-1.5:LRA=11` at 48 kHz mono, 160k, before the mix. Effects got their own treatment, unlike the other pipelines. Each was trimmed to 3 ms before its onset (the first sample above 2% of peak), normalised to a peak of 0.5, given a 60 ms fade, and placed between -24 and -14 dB.

Every paid clip goes through the media cache. `PSYCHOPOMP_MEDIA=plan` lists what would be generated and its cost without calling the API, and exits 1 while anything needs generating. The default, `apply`, buys missing and changed clips, so a plain `cargo run` of a film crate spends money. Always write the mode: `plan` everywhere, `apply` only for what the user has said yes to. Once every clip is there, `plan` writes the film's plan just like `apply` does. `draft` voices every line with macOS `say` stand-ins for free. The next `plan` run lists the drafts as `~` (replace), so the paid run regenerates them. A draft of a changed line also takes the place of its bought clip in `media.lock.json`, so going back to the old wording would buy it again. Copy `media.lock.json` before you draft over bought clips, and put the copy back to undo it. Cache keys are the first 16 hex characters of a SHA-256 over the canonical spec, so changing a word or the voice regenerates that clip. `PSYCHOPOMP_MEDIA=prune` deletes every clip the film no longer declares and every older recording of a reworded line, bought ones too, and `media.lock.json` can't bring them back. Never run it, even though `plan` suggests it, unless the user says those clips can go.

Sam's declarations used a `SoundEffect` struct. At `a32d347d`, each effect is one `media.sfx` call and each line one `media.say` call. Put the direction tag at the start of each line. Sam's narrator chain compiles unchanged:

```rust
let narrator = Voice::eleven("<your voice id>").v4().stability(0.5).similarity(0.75).language("en").seed(1117);
let chime = media.sfx(
    "chime",
    "A single soft, warm marimba note struck with a felt mallet. Short, calm and round, with a brief natural decay. No voice, no other instruments.",
    seconds(1.5),
)?;
let intro = media.say("intro", &narrator, "[calm, warm, clear] The first line of the film.")?;
media.finish()?;
```

With the crate from [Create the film crate](#create-the-film-crate):

```sh
FILM=dns-film
PSYCHOPOMP_MEDIA=plan cargo run -p "psychopomp-$FILM"     # billable characters and seconds, calls nothing
```

Tell the user what it lists and stop. A key in the environment is not a yes. Only after their yes to that:

```sh
FILM=dns-film
PSYCHOPOMP_MEDIA=apply cargo run -p "psychopomp-$FILM"    # buys and locks the missing or changed clips, then writes the plan
```

Sam's run estimated 4,317 characters in the dry run before spending anything. The locks recorded 5,610 credits (6,685 by the account counter), and the agent estimated the cost at under US$2. Voice and effect prompting in general is in [audio.md](audio.md).

## Timing

`frame.rs`, verbatim:

```rust
/// Seconds of title before the voice starts.
pub const LEAD: f64 = 3.0;
/// Seconds after the last word: about 1.5 s of quiet, then the 0.6 s dip.
pub const TAIL: f64 = 2.1;
/// The dip between chapters, in seconds.
pub const TRANSITION: f64 = 0.6;
```

```rust
        let duration = seconds(LEAD) + ctx.audio.duration() + seconds(tail);
        let mut scene = kit.begin(id, duration);
        let spoken = ctx.audio.place(&mut scene, seconds(LEAD));
```

```rust
    pub fn at(&self, phrases: &[&str]) -> u64 {
        self.spoken.at_any(phrases)
    }
```

Each chapter's length comes from its narration. Beats call `at()` with a spoken phrase and its alternate spellings, and panic when none match, so a script edit that drops a cue phrase fails when the plan is written. The closing chapter uses a 9.0 s tail instead of 2.1 s.

## Commands

From Psychopomp's `AGENTS.md`, reordered. Angle brackets are its placeholders and square brackets its options, so read this as a synopsis:

```text
PSYCHOPOMP_MEDIA=plan cargo run -p <scene-crate>             # write a plan or reel. Buys nothing, exits 1 while clips are missing
cargo run --release -- plan validate <plan-or-reel.json>
cargo run --release -- plan motion-gate <plan-or-reel.json>
cargo run --release -- plan check <plan-or-reel.json> [--pops] [--audio] --theme neutral
cargo run --release -- plan audio <plan-or-reel.json> [range | --at TIMES]
cargo run --release -- plan strip <plan-or-reel.json> [range|times] out.png [-n 16] --shutter
cargo run --release -- plan render <plan-or-reel.json> output/<name>.mp4 --theme neutral [--draft]
cargo run --release -- plan frame <plan-or-reel.json> <time[,time...]> out.png [--crop x,y,w,h] --shutter
cargo run --release -- plan snapshot <plan-or-reel.json> <times> <dir> [--compare]
cargo run -p psychopomp-studio -- [--plan <plan-or-reel.json>] # Rune Studio preview + ⌘⇧K knobs
```

Sam's film ran these steps in order, with a `film` binary that wrote the reel and `captions.srt`. On the one-crate layout:

```sh
FILM=dns-film
PLAN="scenes/$FILM/$FILM.reel.json"                  # scenes/$FILM/$FILM.plan.json for a single-scene film
PSYCHOPOMP_MEDIA=plan cargo run -p "psychopomp-$FILM" &&
cargo run --release -- plan check "$PLAN" --pops --audio --theme neutral &&
cargo run --release -- plan snapshot "$PLAN" "intro@2s,close@40%" review/ --shutter --theme neutral &&
cargo run --release -- plan render "$PLAN" "output/$FILM.mp4" --theme neutral --draft &&
cargo run --release -- plan render "$PLAN" "output/$FILM.mp4" --theme neutral
```

The first line buys nothing. When it lists missing or changed clips, it stops the block: ask before `apply` buys them. `intro` and `close` stand for the film's own chapter names. On a plan without chapters, give seconds, as in `"2,6"`.

- Time queries accept seconds, percentages, chapter names and `chapter@time`. Use `chapter@time` for review stills so a still keeps following its chapter when earlier chapters change length.
- `--shutter` renders stills with motion blur, as the film will show them **(inferred)**.
- Render `--draft` first. It is a 1-sample timing pass. Check timing on it before spending the time on the full motion-blur render.

Psychopomp encodes the film itself. The filter templates, verbatim from `encode.rs`, with the command shape assembled. It is a shape, not a command to run:

```text
ffmpeg -y -loglevel error -f rawvideo -pixel_format rgba -video_size 1920x1080 -framerate 60 -i - \
  -i '<clip 1>' -i '<clip 2>' \
  -filter_complex '<per clip: [N:a]atrim=start=S:end=E,volume=GdB,asetpts=PTS-STARTPTS,adelay=MS:all=1[aK]; then: [a1][a2]...amix=inputs=K:duration=longest:normalize=0,alimiter=limit=0.95:level=0:latency=1[aout]>' \
  -map 0:v:0 -map '[aout]' -c:a aac -b:a 192k \
  -c:v libx264 -threads 4 -preset medium -crf 17 -maxrate 14M -bufsize 28M -pix_fmt yuv420p -movflags +faststart out.mp4
```

The mix has a limiter but no loudness target of its own. Sam's film was delivered at -17.0 LUFS and -1.8 dBTP, right at the edge of `verify.sh`'s -16 +/- 1 window.

## Which of the skill's scripts apply

| Script | With Psychopomp |
|---|---|
| `preflight.sh psychopomp` | Yes. Checks ffmpeg, the ElevenLabs key, `cargo` and `bun` |
| `verify.sh output/<film>.mp4` | Yes. Leave out the log argument, since Psychopomp prints no `SYNC` lines |
| `master.sh output/<film>.mp4` | Yes, when `verify.sh` fails on loudness. It applies a static gain to -16 LUFS and a -2 dBFS limiter, and copies the video |
| `contact_sheet.sh` | Yes, on the draft render. `plan strip`, `plan snapshot` and `scripts/sheet.ts` sample from the plan without encoding |
| `loudness.py` | Yes. Measures the clips in `media/` and the final file |
| `narrate.py`, `timeline.py`, `sfx.py`, `music.py`, `duck.ts`, `narrated.py` | No. Psychopomp declares narration and effects in Rust and caches them itself |
| `finish.py` | No. Sam shipped `captions.srt` beside the MP4. To add a soft subtitle track instead, copy it to `output/<film>.srt` and run `python3 "$SKILL/scripts/finish.py" output/<film>.mp4 <out>.mp4` |

## QA and delivery

- Run `plan check --pops --audio`, review `plan snapshot` stills at `chapter@time` points, then the draft render with `contact_sheet.sh`, then the final render and `verify.sh`. The per-frame checklist is in [review.md](review.md).
- Sam's run gated delivery on a `qa-final.py` script, whose source is not in this skill. It required integrated loudness of -18 to -14 LUFS, true peak below -1 dBTP, duration within 0.5 s, a Whisper word error rate of at most 3% and caption timing misses of at most 5%. The render box had `whisper-cli` with `ggml-small.en.bin` for the transcription. Rebuild these checks when the user wants that bar.
- Sam's delivery shipped the `.srt`, a transcript, `claims-and-sources.md` and QA stills with the MP4, and compared SHA-256 hashes after copying.

## Gotchas

- **Never delete `media.lock.json`.** In Sam's run the agent cleared a lock and regenerated seven cached effects for 127 credits.
- **Keep generated files out of syncs.** A sync step overwrote a fresh reel with stale inputs.
- **Do not copy Sam's `review.sh`, `film-review.sh` or `render-final.sh`.** They rsync to his render box with `--delete` and assume a prebuilt renderer.
- **Keep media in the crate that plays it.** Plan asset paths are relative to the crate. Sam's two-crate layout needed `media/` and `media.lock.json` copied into the film crate. One crate avoids that.
- **Missing phrases panic.** If a build panics in `at()`, the narration no longer contains that phrase. Fix the beat or add an alternate spelling.
- **Long runs crash.** The first attempt died mid-run, and a recovery agent found the work tree and carried on. Keep a decision log (`decisions.tsv` with `ts, phase, decision, why, evidence, result`) so another agent can pick the run up.
