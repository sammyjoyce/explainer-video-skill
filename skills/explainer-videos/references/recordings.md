# Cutting real recordings (pipeline E)

Use this pipeline to cut, tighten or package an existing screen recording. `video-edit-cli` and its own skill do the editing as deterministic edits of real footage with provenance. Sam's cuts came out at 1920x1204 and 30 fps, loudness normalised.

## Install

```sh
uv tool install 'video-edit-cli[mlx]'                # 0.1.2 seen on Sam's machine
npx skills add computerlovetech/video-edit-cli       # (inferred from Sam's skill lock file)
video-edit-cli doctor --workflow base
```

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
printf "file '%s'\n" clips/*.mp4 > clips.txt          # zero-pad clip names so the glob sorts in order
ffmpeg -nostdin -v error -y -f concat -safe 0 -i clips.txt -c copy combined.mp4
ffmpeg -nostdin -v error -y -i combined.mp4 -c:v copy -af loudnorm=I=-16:TP=-1.5:LRA=11 \
  -c:a aac -b:a 160k -ar 48000 -ac 2 -movflags +faststart out.mp4
```

The concat demuxer resolves each `file` line relative to the list file, not the working directory. Keep `clips.txt` in the folder that holds `clips/`, as here, or write absolute paths.

Stream copy needs every clip encoded with the same size, frame rate, codec and audio format. Extract them all with one setting (Sam's was 1920x1204, 30 fps, CRF 20, preset `medium`).

Sam used single-pass `loudnorm` here. The pumping that `master.sh` avoids comes from a ducked score, which a plain recording lacks. For a mix with a score, use `master.sh` instead. [audio.md](audio.md) covers loudness targets.

## Checks

```sh
bash "$SKILL/scripts/verify.sh" out.mp4                              # h264, aac, A/V drift, -16 +/- 1 LUFS, true peak <= -1 dBTP
bash "$SKILL/scripts/contact_sheet.sh" out.mp4 review/sheet-1.png 4 3
```

Look at the contact sheet with the Read tool. Then review every cut before delivery, as the tool's method requires, not a sample.
