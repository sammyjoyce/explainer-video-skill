// music.py and sfx.py normalise to --target, the narration's loudness, so each level is dB relative to the voice.
import { TL } from "./timeline";

export const MUSIC_DB = {
  speech: -17,
  pause: -11, // lifts in pauses of PAUSE frames or more
  end: -8, // after the last line
};
const PAUSE = 45; // frames; shorter gaps between lines stay ducked so the music doesn't pump
const HOLD = 6; // frames the duck holds after a line ends, for word tails
const FALL = 0.5; // dB per frame; falls are anticipated so the duck is complete when a line starts
const RISE = 0.3; // dB per frame; a slower release
const FADE = 30; // frames of fade in at the start and fade out at the end
const SILENT = -60;

const lines = TL.segments
  .filter((s) => s.words.length > 0)
  .map((s) => [s.voice, s.words[s.words.length - 1][2]] as const)
  .sort((a, b) => a[0] - b[0]);
const lastLine = Math.max(0, ...lines.map(([, to]) => to));

const target = new Float64Array(TL.total).fill(MUSIC_DB.pause);
target.fill(MUSIC_DB.end, Math.min(lastLine + HOLD, TL.total));
lines.forEach(([from, to], i) => {
  const next = lines[i + 1]?.[0] ?? Infinity;
  const until = next - to < PAUSE ? next : to + HOLD;
  target.fill(MUSIC_DB.speech, from, Math.min(until, TL.total));
});

const curve = Float64Array.from(target);
for (let f = TL.total - 2; f >= 0; f--) curve[f] = Math.min(curve[f], curve[f + 1] + FALL);
for (let f = 1; f < TL.total; f++) curve[f] = Math.min(curve[f], curve[f - 1] + RISE);
const fadeIn = curve[Math.min(FADE, TL.total - 1)];
for (let f = 0; f < Math.min(FADE, TL.total); f++) curve[f] = Math.min(curve[f], SILENT + (f / FADE) * (fadeIn - SILENT));
const tail = Math.max(0, TL.total - FADE - 1);
const fadeOut = curve[tail];
for (let f = tail + 1; f < TL.total; f++) curve[f] = Math.min(curve[f], fadeOut - ((f - tail) / FADE) * (fadeOut - SILENT));

/** Per-frame music gain for <Audio volume={musicVolume}> placed at frame 0. */
export const musicVolume = (f: number) => Math.pow(10, curve[Math.min(TL.total - 1, Math.max(0, Math.round(f)))] / 20);
/** The automation in dB, for checking the mix. */
export const MUSIC_CURVE = curve;
