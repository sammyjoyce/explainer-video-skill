# Cutting real recordings (pipeline E)

Use this pipeline to cut, tighten or package an existing screen recording. `video-edit-cli` and its own skill do the editing as deterministic edits of real footage with provenance. Sam's cuts came out at 1920x1204 and 30 fps, loudness normalised.

## Install

```sh
uv tool install 'video-edit-cli[mlx]==0.1.2'         # the version Sam used
video-edit-cli doctor --workflow base
```

Its skill is by somebody else, so ask the user before you install it. This takes the commit of 0.1.2, which was read for this guide, into the project. Run it from the project root:

```sh
D=$(mktemp -d) &&
git clone -q https://github.com/computerlovetech/video-edit-cli "$D/repo" &&
git -C "$D/repo" checkout -q 69aeeec7dad7470c1379c7115cbd4d96a4be8686 &&
mkdir -p .claude/skills && cp -R "$D/repo/skills/video-edit-cli" .claude/skills/
```

Pi reads `.agents/skills/` instead, so use that folder there.

Copy whole skill folders. One installer copied only `SKILL.md` and dropped the scripts and references beside it.

## Method

The tool's skill runs preflight, workspace, inspect, plan, render preview, review every cut, then master. Follow it for the commands. Keep its workspace (plan and sources) with the deliverable so any cut can be traced to its source and re-rendered.

Sam's feedback on screen-recording edits, verbatim:

> This is great! I do not want the left sidebar cut off though, and I want it to pan/zoom in/out, not just cut

> What we have done in this project is good, but we need to achieve parity with the video `<reference>`.MP4

Both name what is wrong and point at something concrete, a region of the frame or a reference file. Ask for the same when feedback is vague. More on feedback rounds is in [review.md](review.md).

## Concat, then one loudness pass

Extract each clip on its own with frame-pinned audio and video. Concatenate the clips with stream copy. Then run one final pass for loudness. Sam's script notes record why. One decoder per clip deadlocked on a 145-clip plan, and a single long `select` expression ran ffmpeg out of memory.

Sam's master pass for a long screen recording, verbatim:

```python
W, H, FPS = 1920, 1204, 30
CRF, PRESET = 20, "medium"
LUFS, TP, LRA = -16.0, -1.5, 11.0
# concat intermediates with stream copy, then one final pass:
subprocess.run(
    ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", combined,
     "-c:v", "copy",
     "-af", f"loudnorm=I={LUFS}:TP={TP}:LRA={LRA}",
     "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
     "-movflags", "+faststart", OUT], check=True)
```

The same steps in plain ffmpeg:

```sh
T=$(mktemp -d) &&
printf "file '%s'\n" "$PWD"/clips/*.mp4 > "$T/clips.txt" &&
ffmpeg -nostdin -v error -f concat -safe 0 -i "$T/clips.txt" -c copy "$T/combined.mp4" &&
ffmpeg -nostdin -v error -n -i "$T/combined.mp4" -c:v copy -af loudnorm=I=-16:TP=-1.5:LRA=11 \
  -c:a aac -b:a 160k -ar 48000 -ac 2 -movflags +faststart out.mp4
```

Zero-pad the clip names so that the glob sorts them in order. The list holds absolute paths, because the concat demuxer resolves each line relative to the list file. `-n` keeps an `out.mp4` that is already there.

Stream copy needs every clip encoded with the same size, frame rate, codec and audio format. Extract them all with one setting (Sam's was 1920x1204, 30 fps, CRF 20, preset `medium`).

Sam used single-pass `loudnorm` here. The pumping that `master.sh` avoids comes from a ducked score, which a plain recording lacks. For a mix with a score, use `master.sh` instead. [audio.md](audio.md) covers loudness targets.

## Checks

Look through the frames for names, mail addresses, messages, notifications and keys that don't belong in public. Cut them or cover them, and ask the user when you aren't sure.

```sh
bash "$SKILL/scripts/verify.sh" out.mp4                              # h264, aac, A/V drift, -16 +/- 1 LUFS, true peak <= -1 dBTP
bash "$SKILL/scripts/contact_sheet.sh" out.mp4 review/sheet-1.png 4 3
```

Look at the contact sheet with the Read tool. Then review every cut before delivery, as the tool's method requires, not a sample.
