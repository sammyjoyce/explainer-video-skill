import contextlib
import io
import json
import unittest
from pathlib import Path

from support import workdir

import timeline


def words(*items):
    return [{"w": w, "start": s, "end": e} for w, s, e in items]


SCRIPT = {"segments": {"intro": "Hello there. Watch this.", "core": "The circle grows."}}
TIMING = {
    "intro": {"duration": 2.0, "text": "Hello there. Watch this.",
              "words": words(("Hello", 0.0, 0.3), ("there.", 0.3, 0.8), ("Watch", 1.0, 1.3), ("this.", 1.3, 1.9))},
    "core": {"duration": 1.5, "text": "The circle grows.",
             "words": words(("The", 0.0, 0.2), ("circle", 0.2, 0.7), ("grows.", 0.7, 1.4))},
}


class TimelineTest(unittest.TestCase):
    def test_segments_follow_measured_clip_durations(self):
        tl = timeline.build(SCRIPT, TIMING, "audio", fps=30, lead=0.5, tail=0.5, outro=2.0, holds={"intro": 1.0})
        intro, core = tl["segments"]
        self.assertEqual((intro["start"], intro["voice"], intro["end"]), (0, 15, 120))
        self.assertEqual((core["start"], core["voice"], core["end"]), (120, 135, 195))
        self.assertEqual(tl["total"], 255)
        self.assertEqual(core["audio"], "audio/core.mp3")
        self.assertEqual(core["words"][1], ["circle", 141, 156])

    def test_captions_break_at_sentence_ends_and_never_overlap(self):
        tl = timeline.build(SCRIPT, TIMING, "audio", fps=30, lead=0.5, tail=0.5, outro=0, holds={})
        self.assertEqual([c[2] for c in tl["captions"]], ["Hello there.", "Watch this.", "The circle grows."])
        for a, b in zip(tl["captions"], tl["captions"][1:]):
            self.assertLessEqual(a[1], b[0])
            self.assertLess(a[0], a[1])

    def test_stale_timing_is_rejected(self):
        stale = {**TIMING, "core": {**TIMING["core"], "text": "The square grows."}}
        with self.assertRaises(SystemExit):
            timeline.build(SCRIPT, stale, "audio", fps=30, lead=0, tail=0, outro=0, holds={})

    def test_command_needs_every_mp3_and_writes_audio_paths_relative_to_public(self):
        with workdir() as tmp:
            Path("script.json").write_text(json.dumps(SCRIPT))
            (tmp / "public" / "audio").mkdir(parents=True)
            (tmp / "public" / "audio" / "timing.json").write_text(json.dumps(TIMING))
            with self.assertRaises(SystemExit) as ctx:
                timeline.main(["script.json", "--timing", "public/audio/timing.json", "--out", "src/timeline.json"])
            self.assertIn("intro, core; run narrate.py first", str(ctx.exception))
            for key in SCRIPT["segments"]:
                (tmp / "public" / "audio" / f"{key}.mp3").write_bytes(b"")
            with contextlib.redirect_stdout(io.StringIO()):
                timeline.main(["script.json", "--timing", "public/audio/timing.json", "--out", "src/timeline.json"])
            tl = json.loads((tmp / "src" / "timeline.json").read_text())
        self.assertEqual(tl["segments"][0]["audio"], "audio/intro.mp3")


if __name__ == "__main__":
    unittest.main()
