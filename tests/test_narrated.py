import sys
import types
import unittest
from unittest import mock

import support  # noqa: F401  puts the scripts on the path


def captions(words):
    """The captions narrated.py gives Manim for these words, as (start, end, text). Manim itself is not needed."""
    manim = types.ModuleType("manim")
    manim.Scene = object
    with mock.patch.dict(sys.modules, {"manim": manim}):
        sys.modules.pop("narrated", None)
        import narrated
    seen = []
    scene = narrated.NarratedScene()
    scene.add_subcaption = lambda text, duration, offset: seen.append((offset, offset + duration, text))
    scene._captions([{"w": w, "start": a, "end": b} for w, a, b in words])
    return seen


class Captions(unittest.TestCase):
    def test_never_overlap_when_the_words_follow_without_a_pause(self):
        said = captions([("One", 0.0, 0.4), ("byte.", 0.4, 0.9), ("Two", 0.9, 1.3), ("bytes.", 1.35, 1.8)])
        self.assertEqual([text for _, _, text in said], ["One byte.", "Two bytes."])
        self.assertLessEqual(said[0][1], said[1][0])

    def test_stay_a_moment_longer_when_there_is_a_pause(self):
        said = captions([("One.", 0.0, 0.5), ("Two.", 2.0, 2.5)])
        self.assertAlmostEqual(said[0][1], 0.65)
        self.assertAlmostEqual(said[1][1], 2.65)

    def test_always_last_a_while_even_with_odd_word_times(self):
        for second in (1.0, 0.8):  # the next word starts with this one, or before it
            said = captions([("One.", 1.0, 1.2), ("Two.", second, 1.4)])
            self.assertTrue(all(end > start for start, end, _ in said), said)


if __name__ == "__main__":
    unittest.main()
