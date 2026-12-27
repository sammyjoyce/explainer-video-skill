import data from "./timeline.json";

export type Word = [word: string, from: number, to: number];
export type Segment = { key: string; start: number; voice: number; end: number; audio: string; words: Word[] };
export type Caption = [from: number, to: number, text: string];
export type Timeline = { fps: number; total: number; segments: Segment[]; captions: Caption[] };

export const TL = data as unknown as Timeline;
const BY_KEY = new Map(TL.segments.map((s) => [s.key, s]));

export const segment = (key: string): Segment => {
  const s = BY_KEY.get(key);
  if (!s) throw new Error(`No segment ${key} in timeline.json; run narrate.py and timeline.py`);
  return s;
};

const norm = (w: string) => w.toLowerCase().replace(/[^\p{L}\p{M}\p{N}_']/gu, "");

/**
 * Frame, relative to the segment's start, when the nth `word` (or any spelling in a list) is spoken,
 * `offset` frames early. Throws when the word is missing, so a script edit can't silently break a cue.
 */
export const cue = (key: string, word: string | string[], nth = 1, offset = -6): number => {
  const s = segment(key);
  const targets = new Set((Array.isArray(word) ? word : [word]).map(norm));
  const hits = s.words.filter(([w]) => targets.has(norm(w)));
  if (hits.length < nth) throw new Error(`cue ${JSON.stringify(word)} (#${nth}) not in segment ${key}`);
  return hits[nth - 1][1] + offset - s.start;
};
