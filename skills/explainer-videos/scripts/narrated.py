"""NarratedScene: sync a Manim CE scene to per-segment narration from narrate.py.

Copy this file next to scene.py, then:

    from narrated import *          # re-exports manim's names

    class Explainer(NarratedScene):
        def construct(self):
            self.say("intro1")                       # starts intro1.mp3 + captions now
            self.play(Write(title))
            self.at("circle")                        # wait until "circle" is spoken
            self.play(Create(circle))
            self.done()                              # hold until the clip (+PAD) ends

Rules: every say() is closed by done() before the next say(). Animations between
them must fit in the clip; done() prints "SYNC ... overran" to stderr when they don't.
Captions are emitted with add_subcaption, so Manim writes <Scene>.srt next to the MP4.
"""
import json, re, sys
from pathlib import Path

from manim import *  # noqa: F401,F403

AUDIO = Path("audio")  # relative to the directory manim is run from
PAD = 0.35             # breathing room after each clip
CAPTION_CHARS = 42


def _norm(s):
    return re.sub(r"[^\w']", "", s).lower()


class NarratedScene(Scene):
    def setup(self):
        self.timing = json.loads((AUDIO / "timing.json").read_text())
        self._seg = None

    @property
    def now(self):
        return self.renderer.time

    def say(self, key, gain=None):
        if self._seg:
            raise RuntimeError(f"say({key!r}) before done() for {self._seg[0]!r}")
        t = self.timing[key]
        self.add_sound(str(AUDIO / f"{key}.mp3"), gain=gain)
        self._seg = (key, self.now)
        self._end = self.now + t["duration"] + PAD
        self._captions(t["words"])

    def remaining(self):
        """Seconds left in the current clip; use as a run_time budget. At least one frame, because Manim refuses a run_time of 0."""
        return max(1 / config.frame_rate, self._end - self.now)

    def at(self, word, nth=1, offset=-0.2):
        """Wait until the nth occurrence of `word` (or any of a tuple of spellings) is spoken."""
        key, start = self._seg
        targets = {_norm(w) for w in ((word,) if isinstance(word, str) else word)}
        hits = [w["start"] for w in self.timing[key]["words"] if _norm(w["w"]) in targets]
        if len(hits) < nth:
            raise KeyError(f"{word!r} (#{nth}) not in segment {key!r}")
        left = start + hits[nth - 1] + offset - self.now
        if left > 0.01:
            self.wait(left)
        elif left < -0.3:
            print(f"SYNC {key}: cue {word!r} late by {-left:.2f}s", file=sys.stderr)

    def done(self):
        key, _ = self._seg
        left = self._end - self.now
        if left > 0.01:
            self.wait(left)
        elif left < -max(0.05, 1 / config.frame_rate):  # play() and wait() round up to whole frames
            print(f"SYNC {key}: overran by {-left:.2f}s", file=sys.stderr)
        self._seg = None

    def _captions(self, words):
        line = []
        for i, w in enumerate(words):
            line.append(w)
            text = " ".join(x["w"] for x in line)
            last = i == len(words) - 1
            nxt = len(text) + 1 + len(words[i + 1]["w"]) if not last else 0
            if last or nxt > CAPTION_CHARS or text[-1] in ".?!;:":
                # Stay 0.15 s longer, but not into the next caption, as long as that one starts later than this one.
                end = line[-1]["end"] + 0.15
                if not last and words[i + 1]["start"] > line[0]["start"]:
                    end = min(end, words[i + 1]["start"])
                self.add_subcaption(text, duration=end - line[0]["start"], offset=line[0]["start"])
                line = []
