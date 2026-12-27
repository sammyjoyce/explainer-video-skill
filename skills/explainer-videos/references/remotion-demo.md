# Product demo over real UI (pipeline C)

A launch or demo video for a real app, built from screenshots of the running product with its real colours and fonts, an animated cursor and zooms, voice-over and a light ducked music bed. Sam made one demo in two cuts, 0:38 and 3:01, at 1920x1080 and 30 fps with captions burned in. It took about 6 h and about 13 of his prompts, including a false start. It reuses the pipeline B starter in `../assets/remotion/`, so read [remotion-film.md](remotion-film.md) for the starter's files and commands.

## Contents

- Sam's brief
- Requirements
- Project layout
- Capture the real app
- Brand
- Zoom and cursor
- Two cuts
- Voice, music and captions
- Render, loudness and checks

## Sam's brief

This is the brief Sam sent, verbatim. Start from it and change only the product details:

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

The brief carries its own gates. Show the brief (step 1) and wait for approval. Show the script (step 2) and wait again. Do not start the project before both are approved. The free tracer render in a scratch folder ([stages.md](stages.md#preflight-and-tracer-render)) is the only Remotion work before that.

Sam used Oracle, a CLI that sends files to GPT Pro, for a second-opinion script review on this pipeline. Any strong second model works. His prompt:

> This is great! Have the oracle review the script and make any fixes/adjustments. Something we need to ensure is that we prioritise the `<topic>` use case higher. I am happy with it, we are now just refining

Mistakes from his runs, and how to avoid them:

- An agent built a Manim mechanism explainer when Sam wanted a product promo. His feedback "Not quite right, needed to be a product promo/demo…" fits this mistake **(inferred)**. When the request only names the app or one of its features, ask which one is wanted before starting. When it already says so, don't ask again.
- The brief asked for a product name and URL that did not exist yet. Ask what does not exist yet, and never invent a name, URL or logo.
- Labels can undercut the video. Sam's steer was "I don't want it to have "demo data" or prototype - the video is the demo/prototype". Seed realistic data and keep "demo", "sample" and "prototype" off screen.

## Requirements

Sam's demo pinned Remotion 4.0.535, `@remotion/google-fonts` 4.0.535, React 19.3.0, Playwright 1.63.0 and TypeScript 5.9.3. The starter pins Remotion 4.0.538 and React 19.3.1. Keep the starter's versions and add:

```sh
npm i -D playwright@1.63.0 && npx playwright install chromium
npm i @remotion/google-fonts@4.0.538      # only when the product uses a Google font
```

Keep every `@remotion/*` package on the same version as `remotion`.

Remotion has a licence of its own. It is free for individuals, non-profits and companies with up to 3 employees, also for commercial films. Larger companies need a paid one ([terms](https://www.remotion.dev/license), read for 4.0.538). If the film is for such a company, tell the user before you start.

## Project layout

Sam's layout:

```text
demo-video/
  README.md  package.json  package-lock.json  tsconfig.json
  capture.mjs  capture-long.mjs  clean-ui.mjs      Playwright scripts against the real app with a mock backend
  narrate.py  check-cues.py  script.json  script-long.json
  src/  index.tsx  Launch.tsx  Long.tsx
  public/  audio/{<key>.mp3, timing.json, music.mp3}  audio-long/...  shots/{*.png, boxes.json}  shots-long/...
  out/
```

The contents of `clean-ui.mjs` were not recovered. With the starter, the same project becomes:

| Sam's file | With the starter |
|---|---|
| `capture.mjs`, `capture-long.mjs` | `capture.mjs` (below), writing `public/shots/` |
| `narrate.py` | `npm run voice`, the skill's `narrate.py` |
| `check-cues.py` (fails on any cue word missing from the narration) | `cue()` in `src/timeline.ts`, which throws on a missing word |
| `Launch.tsx` with hand-set times | The starter's `Film` composition, timed by `timeline.py` from the clips, plus the kinetic-text scene under [Two cuts](#two-cuts) |
| `Long.tsx` with a computed timeline | A second project from the starter that reuses the captures |

## Capture the real app

Run the app locally against a mock backend, as Sam's scripts did, or with a seeded test account. Never capture live or copied customer data, because the shots end up in a film that others see. Capture with a 1600x900 viewport, `deviceScaleFactor: 2` and `reducedMotion: "reduce"`. Save each UI state as a PNG and the bounds of the elements a scene will zoom into or point at in `boxes.json`. The 2x captures keep text sharp when a zoom scales a shot up.

```js
// capture.mjs. One PNG per UI state plus the bounds of the elements a scene zooms into or points at.
import { chromium } from "playwright";
import { mkdirSync, writeFileSync } from "node:fs";

const APP = process.env.APP_URL ?? "http://localhost:3000";
const OUT = "public/shots";
const STATES = [
  { name: "home", go: (p) => p.goto(APP), boxes: { title: "h1", create: "text=New project" } },
  { name: "create", go: (p) => p.click("text=New project"), boxes: { name: "input", save: "text=Save" } },
];

mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 2, reducedMotion: "reduce" });
const boxes = {};
for (const s of STATES) {
  await s.go(page);
  await page.waitForLoadState("networkidle");
  await page.screenshot({ path: `${OUT}/${s.name}.png` });
  boxes[s.name] = {};
  for (const [id, selector] of Object.entries(s.boxes)) {
    const box = await page.locator(selector).first().boundingBox();
    if (!box) throw new Error(`${s.name}: ${selector} is not visible`);
    boxes[s.name][id] = box;
  }
}
writeFileSync(`${OUT}/boxes.json`, JSON.stringify(boxes, null, 1));
await browser.close();
console.log(`captured ${STATES.length} states to ${OUT}`);
```

Add `"capture": "node capture.mjs"` to `package.json`. `boxes.json` is `{state: {id: {x, y, width, height}}}` in CSS pixels of the 1600x900 viewport.

- Point selectors at tight elements such as a button, an input or a card. A block element spans the full content width (an `h1` measured 1504 px wide in testing), so zooming into it barely zooms.
- Re-run the capture after any UI or data change. The zoom code throws when a box id is missing.
- Look at every PNG with the Read tool before animating. A spinner, an empty state or a cookie banner in a capture ruins the beat.

## Brand

Take colours, fonts and the logo from the product's codebase, not from memory. Look in CSS custom properties, the Tailwind or theme config, and the logo SVG in the repo. Sam's demo loaded Cabin with `@remotion/google-fonts`. Use the product's own fonts. Set `BG` and `FONT` in `src/scenes.tsx` to the brand's values. The brief rules out "generic gradients or stock-looking styles".

## Zoom and cursor

Remotion zooms into and moves a cursor between the bounds in `boxes.json`. This component does both. It maps the 1600x900 capture onto the 1920x1080 frame, clamps the zoom so the screenshot's edge never shows, and counter-scales the cursor so it keeps its size while zoomed:

```tsx
// src/shot.tsx
import type { FC } from "react";
import { AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame } from "remotion";
import boxes from "../public/shots/boxes.json";

type Box = { x: number; y: number; width: number; height: number };
const BOXES = boxes as Record<string, Record<string, Box>>;
const W = 1920, H = 1080, K = W / 1600; // capture viewport is 1600x900 CSS px
const ease = { easing: Easing.inOut(Easing.cubic), extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

const centre = (shot: string, id: string) => {
  const b = BOXES[shot]?.[id];
  if (!b) throw new Error(`No box ${id} for shot ${shot} in boxes.json; re-run the capture`);
  return { x: (b.x + b.width / 2) * K, y: (b.y + b.height / 2) * K, w: b.width * K };
};

type ShotProps = {
  shot: string;
  zoom?: { to: string; from: number; until: number; max?: number };
  cursor?: { from: string; to: string; start: number; arrive: number };
};

export const Shot: FC<ShotProps> = ({ shot, zoom, cursor }) => {
  const frame = useCurrentFrame();
  const p = zoom ? interpolate(frame, [zoom.from, zoom.until], [0, 1], ease) : 0;
  const t = zoom ? centre(shot, zoom.to) : { x: W / 2, y: H / 2, w: W };
  const z = 1 + (Math.max(1, Math.min(zoom?.max ?? 2.2, (W * 0.45) / t.w)) - 1) * p;
  const cx = W / 2 + (t.x - W / 2) * p, cy = H / 2 + (t.y - H / 2) * p;
  const tx = Math.min(0, Math.max(W - W * z, W / 2 - cx * z)); // never show past the screenshot's edge
  const ty = Math.min(0, Math.max(H - H * z, H / 2 - cy * z));
  let pointer = null;
  if (cursor) {
    const a = centre(shot, cursor.from), b = centre(shot, cursor.to);
    const q = interpolate(frame, [cursor.start, cursor.arrive], [0, 1], ease);
    const press = interpolate(frame, [cursor.arrive, cursor.arrive + 4, cursor.arrive + 10], [1, 0.8, 1], ease);
    pointer = (
      <svg width={28} height={28} viewBox="0 0 20 28" style={{ position: "absolute", left: a.x + (b.x - a.x) * q, top: a.y + (b.y - a.y) * q, transformOrigin: "0 0", transform: `scale(${press / z})` }}>
        <path d="M1 1 L1 22 L6.5 16.5 L10 25 L13.5 23.5 L10 15 L17 15 Z" fill="white" stroke="black" strokeWidth={1.5} />
      </svg>
    );
  }
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <div style={{ position: "absolute", width: W, height: H, transformOrigin: "0 0", transform: `translate(${tx}px, ${ty}px) scale(${z})` }}>
        <Img src={staticFile(`shots/${shot}.png`)} style={{ width: W, height: H }} />
        {pointer}
      </div>
    </AbsoluteFill>
  );
};
```

Write one scene per feature beat in `src/scenes.tsx` and time the moves to cue words. Import `Shot` at the top of the file:

```tsx
import { Shot } from "./shot";

const CreateProject: FC<SceneProps> = ({ segment }) => {
  const save = cue(segment.key, "save");
  return <Shot shot="create" zoom={{ to: "save", from: save - 10, until: save + 20 }} cursor={{ from: "name", to: "save", start: save - 20, arrive: save }} />;
};
```

Register each one in `SCENES`, as shown under [Two cuts](#two-cuts).

- Land the cursor on the word that names the action. Start the zoom just before it.
- One zoom and one cursor move per beat is enough. The brief asks for "subtle motion".
- The hook and the closing line are kinetic text, not screenshots, with no more than 6 words on screen at once.

## Two cuts

Sam rendered a 38 s launch cut and a 3:01 long cut from the same captures.

- **Launch cut (`Launch`).** Hand-set absolute times at 30 fps with `DURATION = 38`, for frame-level control of the kinetic text.
- **Long cut (`LaunchLong`).** The timeline was computed from measured clip durations, verbatim:

  ```tsx
  let clock = 0;
  for (const s of ORDER) {
    const voice = clock + (LEAD[s] ?? 0.25);
    SEG[s] = { start: clock, voice, end: voice + T[s]!.duration + (TAIL[s] ?? 0.45) };
    clock = SEG[s].end;
  }
  export const LONG_DURATION = Math.ceil(clock);
  ```

  This is what `timeline.py` does with its defaults (`--lead 0.25 --tail 0.45`).

Build the launch cut the brief asks for on the starter's `Film` composition. `Film` already times every scene to the words, burns in captions and ducks the music with `duck.ts`, so the cut needs no hand-set clock. Name the segments after the brief's beats:

```json
{"voice_id": "<from narrate.py --list-voices>", "model_id": "eleven_v4",
 "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
 "segments": {"hook": "...", "problem": "...", "feature1": "...", "feature2": "...", "feature3": "...", "close": "..."}}
```

Register a scene for every key. A key without one draws `Placeholder`, which must never ship. The hook and the close are kinetic text, and the problem line can be kinetic text or a shot. Add `Kinetic` to `src/scenes.tsx` below `CreateProject`, and replace its `SCENES`:

```tsx
const MAX_WORDS = 6;

/** Kinetic text: each word springs in as it is spoken, at most MAX_WORDS on screen at once. */
const Kinetic: FC<SceneProps> = ({ segment }) => {
  const frame = useCurrentFrame() + segment.start; // segment.words hold film frames, not segment frames
  const { fps } = useVideoConfig();
  const spoken = segment.words.filter(([, from]) => from - 6 <= frame).length;
  const first = Math.floor(Math.max(0, spoken - 1) / MAX_WORDS) * MAX_WORDS;
  return (
    <AbsoluteFill style={{ flexDirection: "row", flexWrap: "wrap", justifyContent: "center", alignContent: "center", columnGap: 32, padding: 160, fontFamily: FONT, fontSize: 120, fontWeight: 800, color: "white" }}>
      {segment.words.slice(first, first + MAX_WORDS).map(([w, from], i) => {
        const p = spring({ frame: frame - from + 6, fps, config: { damping: 200 }, durationInFrames: 12 });
        return <span key={first + i} style={{ opacity: p, transform: `translateY(${40 * (1 - p)}px)` }}>{w}</span>;
      })}
    </AbsoluteFill>
  );
};

export const SCENES: Record<string, FC<SceneProps>> = {
  hook: Kinetic,
  problem: Kinetic,
  feature1: CreateProject,
  close: Kinetic,
};
```

- Each word lands 6 frames before it is spoken, the same lead `cue()` uses. Words keep their final places while the line builds, so nothing reflows.
- A line over six words splits across two screens. Keep the closing line to six words or fewer, so the film ends on the product name and URL.
- Add the product's logo to the close. Copy the repo's SVG to `public/logo.svg` and draw it with `<Img src={staticFile("logo.svg")} />`, importing `Img` and `staticFile` from `remotion`.

Then set the length. `npm run timeline` prints it. Aim for 30 to 45 s, with each feature beat at 5 to 8 s. Hold the closing line to the last frame instead of ending on an empty outro, and lengthen a short beat with its own hold:

```sh
npm run timeline -- --hold close=3 --outro 0
npm run timeline -- --hold feature1=1.5 --hold close=3 --outro 0
```

Repeat the same flags on every re-run.

**A long cut as well.** Sam's long cut reused the captures with its own script. Make it a second project from the starter, copy `capture.mjs`, `public/shots/` and `src/shot.tsx` into it, and run the pipeline B commands in [remotion-film.md](remotion-film.md).

## Voice, music and captions

- **Voice.** Once the user approves the script, run `npm run voice -- --dry-run`, tell them what it would buy, and run `npm run voice -- --paid` after their yes. Sam's demo used the same `narrate.py` as pipeline A. His long cut used `eleven_v4` with "Stuart", a male Australian voice from the ElevenLabs library, at `stability` 0.5 and `similarity_boost` 0.75. Voice choice is covered in [audio.md](audio.md). The brief puts voice before the render and the cut is short, so no approval of a scratch cut is needed. Until the yes, time the cut on `npm run voice:scratch`.
- **Music.** The brief asks for "a light music bed under it that ducks during speech". Write a single-prompt `music.json`, run `npm run music -- --dry-run`, get the yes, run `npm run music -- --paid`, and set `MUSIC` to `"audio/music.mp3"` in `src/Film.tsx`. The starter's `duck.ts` ducks it per frame with no edits. Sam's demo used a simpler rule that ducks within 0.35 s of any speech. Both are in [audio.md](audio.md).
- **Captions.** "Burned in" means Remotion draws them into the frame, which the starter's `Captions` already does. Sam's were React overlays with at most six words per line. The starter breaks lines at 42 characters, so rebuild them from the words in `src/Film.tsx`. Skip the kinetic-text segments, whose words are already on screen:

```tsx
const KINETIC = new Set(["hook", "problem", "close"]);
const WORDS_PER_LINE = 6;
const LINES: [number, number, string][] = TL.segments
  .filter((s) => !KINETIC.has(s.key))
  .flatMap((s) => {
    const lines: [number, number, string][] = [];
    for (let i = 0; i < s.words.length; i += WORDS_PER_LINE) {
      const chunk = s.words.slice(i, i + WORDS_PER_LINE);
      lines.push([chunk[0][1], chunk[chunk.length - 1][2] + 5, chunk.map(([w]) => w).join(" ")]);
    }
    return lines;
  });
LINES.forEach((line, i) => {
  if (LINES[i + 1]) line[1] = Math.min(line[1], LINES[i + 1][0]);
});
```

Then use `LINES.find(...)` in place of `TL.captions.find(...)` inside `Captions`.

This section's code was checked in a copy of the starter, with `src/shot.tsx`, a test capture and a scratch-voice script. `npx tsc --noEmit` passed. The rendered cut showed at most six kinetic words and six caption words at a time, and it passed `verify.sh` after `master.sh`.

## Render, loudness and checks

```sh
npx remotion render src/index.ts Film out/launch.mp4 --codec h264 --crf 16 &&
bash "$SKILL/scripts/master.sh" out/launch.mp4 &&
bash "$SKILL/scripts/verify.sh" out/launch.mp4 &&
bash "$SKILL/scripts/contact_sheet.sh" out/launch.mp4 review/sheet-1.png 4 3
```

`npm run master` and `npm run verify` touch only `out/film.mp4`, so call the scripts on the named file. `master.sh` applies one static gain, which keeps the ducking intact. Sam's demo normalised each cut with single-pass `loudnorm=I=-16:TP=-1.5:LRA=11` after the render instead.

- Step 5 of the brief is the review. Read the contact sheet with the Read tool. Then render a still at every cue frame, as in `npx remotion still src/index.ts Film review/f221.png --frame=221`. `src/timeline.json` holds each word's frame. Check for overlapping text, unreadable UI and drift between voice and visuals. The per-frame checklist is in [review.md](review.md).
- For 4K, which Sam asked for once ("Can we render the video as 4k?"), add `--scale 2` to the render. It outputs 3840x2160.
