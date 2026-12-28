# explainer-video-skill

`explainer-videos` is an Agent Skill for Claude Code that makes narrated explainer videos. It takes a request such as "make an explainer video about how DNS resolution works" through a brief, a script, ElevenLabs narration with word timings, animation timed to those words, sound effects, a ducked music bed and captions. The result is an MP4 mastered to -16 LUFS.

The skill packages Sam's working setup. It covers five pipelines and picks one by task:

| Pipeline | Use it for |
|---|---|
| A. Manim | Concept, protocol and codebase explainers in a 3Blue1Brown style. The default for explainers |
| B. Remotion film | Illustrated films with full sound design and a score |
| C. Remotion over Playwright captures | Product demos that show the real app |
| D. Psychopomp | Crafted motion graphics with 60 fps motion blur |
| E. video-edit-cli | Cutting and tightening real screen recordings |

## Install the skill

Claude Code loads personal skills from `~/.claude/skills/`. Clone this repo, then link the skill folder there so a `git pull` updates it:

```sh
git clone https://github.com/sammyjoyce/explainer-video-skill.git ~/code/explainer-video-skill
mkdir -p ~/.claude/skills
ln -s ~/code/explainer-video-skill/skills/explainer-videos ~/.claude/skills/explainer-videos
```

To share it with one project instead, copy `skills/explainer-videos` into that project's `.claude/skills/`. Copy the whole folder. A skill copied without its `scripts/` and `references/` loads but cannot run.

Or install a copy with the `skills` CLI. It copies the whole skill folder, scripts and references included, into `~/.claude/skills/`:

```sh
npx skills add sammyjoyce/explainer-video-skill -g -a claude-code
```

[Pi](https://github.com/earendil-works/pi) reads personal skills from `~/.agents/skills/`. Link the folder there too:

```sh
mkdir -p ~/.agents/skills
ln -s ~/code/explainer-video-skill/skills/explainer-videos ~/.agents/skills/explainer-videos
```

The skill loads by itself when you ask for an explainer video, a product demo or a narrated walkthrough. You don't need a slash command.

## Install the tools

The scripts need only the Python 3 standard library, ffmpeg and ffprobe. Each pipeline adds its own renderer.

```sh
brew install ffmpeg-full uv node cairo pango pkg-config
echo 'export PATH="$(brew --prefix ffmpeg-full)/bin:$PATH"' >> ~/.zshrc
uv tool install manim
uv tool update-shell
exec zsh
bash ~/.claude/skills/explainer-videos/scripts/preflight.sh manim
```

`ffmpeg-full` adds the `drawtext` filter, so contact sheets carry timestamps. Manim builds against cairo and pango. On NixOS, `pip install manim` fails, so use `nix build nixpkgs#manim` instead. For pipelines B and C, run `preflight.sh remotion`. For D, run `preflight.sh psychopomp`.

`preflight.sh` prints OK, WARN or FAIL for each tool, ffmpeg filter, font and the key. It never prints the key itself. Fix every FAIL before you start a video. A missing key is only a WARN, because the free first video below needs none.

For paid narration, sound effects and music, export `ELEVENLABS_API_KEY` from your secrets manager. Don't put it in a file inside the project. If your shell sets `ELEVEN_API_KEY` instead, the scripts stop and say so.

## Make a first video for free

macOS `say` stands in for ElevenLabs, so this test spends no credits. Apple allows its voices only for personal, non-commercial projects, so don't publish a film that uses them. It makes a folder of its own:

```sh
SKILL=~/.claude/skills/explainer-videos
mkdir first-explainer && cd first-explainer && mkdir review &&
cp "$SKILL/assets/script.json" "$SKILL/assets/manim/scene.py" "$SKILL/scripts/narrated.py" . &&
python3 "$SKILL/scripts/narrate.py" script.json --out audio --provider say &&
manim -ql --disable_caching scene.py Explainer > review/render.log 2>&1 || { tail -30 review/render.log; false; } &&
python3 "$SKILL/scripts/finish.py" media/videos/scene/480p15/Explainer.mp4 explainer.mp4 &&
bash "$SKILL/scripts/master.sh" explainer.mp4 &&
bash "$SKILL/scripts/verify.sh" explainer.mp4 review/render.log
```

You should see six PASS lines and a 12-second `explainer.mp4` with captions. To use a real voice, run `narrate.py --list-voices`, put a voice ID in `script.json`, and replace `--provider say` with `--paid`. Without `--paid` the scripts buy nothing and say what it would cost.

## Run the tests

Run these from the repo root:

```sh
(cd tests && python3 -m unittest discover -s . -t .)
python3 tests/check_skill.py
bash tests/smoke_manim.sh
bash tests/smoke_remotion.sh
```

The 61 unit tests take about 6 seconds and need no network. `check_skill.py` checks the skill's structure and docs. `smoke_manim.sh` renders a full Manim film with the scratch voice. Set `MANIM=/path/to/manim` if `manim` is not on `PATH`. `smoke_remotion.sh` runs `npm install` and renders a full Remotion film.

The unit tests replace the ElevenLabs API with a fake that returns real MP3 audio. They check caching, take restores, dry runs, stitching retries, normalisation, mastering and verification without a key. The smoke tests need macOS for `say`.

`check_skill.py` fails when SKILL.md or a reference names a script flag that does not exist, or links to a missing file or heading. It also fails when a JSON asset holds a real-looking voice ID, or a file holds a key-shaped string or a home-directory path. To keep client and personal names out, list them one per line in `~/.config/explainer-video-skill/private-terms`, or point `EXPLAINER_PRIVATE_TERMS` at another file. The check then fails on any of them as a whole word in the working tree's text files. It does not scan git history or binary files. The list lives outside the repo, so a copy of the checkout never carries it.

Share the skill through git or `git archive`, not a zip of your working folder. A working folder can hold Python bytecode and render output that git ignores.

## What is inside

```text
skills/explainer-videos/
  SKILL.md              routing, rules for every pipeline, quick starts, script index, data shapes
  references/           one file per pipeline, plus stages, audio and review
  scripts/              narrate, sfx, music, timeline, finish, master, verify, preflight, contact sheet
  assets/script.json    example narration script
  assets/manim/         starter NarratedScene
  assets/remotion/      starter Remotion project: timeline, word cues, music ducking, captions
tests/                  unit tests, smoke tests, check_skill.py
```

## Where it came from

The skill was built from Sam's projects and his session history across Claude Code, pi, Amp, Antigravity and Codex. The Manim scripts and `references/manim-style.md` come from his `making-explainer-videos` skill. The audio, timeline and mastering scripts generalise the per-project scripts from his Remotion film. Sam's prompts in `references/stages.md` are quoted as he wrote them, with client subjects replaced by placeholders such as `<topic>`.

## License

MIT, see [LICENSE](LICENSE). The excerpts from Psychopomp keep their own notice in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
