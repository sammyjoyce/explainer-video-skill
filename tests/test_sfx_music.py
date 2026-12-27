import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from support import env, tone, workdir

import eleven
import loudness
import music
import sfx


class FakeAudioApi:
    def __init__(self):
        self.calls = []

    def __call__(self, path, key, body=None, **_):
        assert key == "test-key"
        self.calls.append((path, body))
        seconds = body.get("duration_seconds") or 3.0
        with tempfile.TemporaryDirectory() as tmp:
            return tone(Path(tmp) / "x.mp3", seconds, freq=440 + 10 * len(self.calls), gain_db=-3).read_bytes()   # no two alike


def quiet(fn, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        fn(*args)


SOUNDS = {"sounds": {"whoosh": {"prompt": "Very soft airy whoosh, no impact", "seconds": 1.2, "influence": 0.6},
                     "bed": {"prompt": "Quiet cafe room tone", "seconds": 3, "influence": 0.4, "loop": True}}}


class SfxTest(unittest.TestCase):
    def test_generates_normalises_and_caches(self):
        fake = FakeAudioApi()
        with workdir() as tmp, env(ELEVENLABS_API_KEY="test-key"), mock.patch.object(eleven, "request", fake):
            Path("sfx.json").write_text(json.dumps(SOUNDS))
            quiet(sfx.main, ["sfx.json", "--out", "audio/sfx", "--paid"])
            self.assertEqual(len(fake.calls), 2)
            self.assertEqual(fake.calls[1][1]["loop"], True)
            lufs, _ = loudness.measure(tmp / "audio/sfx/bed.mp3")
            self.assertAlmostEqual(lufs, -23.0, delta=1.0)
            manifest = json.loads((tmp / "audio/sfx/manifest.json").read_text())
            self.assertEqual(manifest["bed"]["loop"], True)

            with env(ELEVENLABS_API_KEY=None):
                quiet(sfx.main, ["sfx.json", "--out", "audio/sfx"])
            self.assertEqual(len(fake.calls), 2, "cached sounds make no requests")

            edited = json.loads(json.dumps(SOUNDS))
            edited["sounds"]["whoosh"]["prompt"] += ", gentler"
            Path("sfx.json").write_text(json.dumps(edited))
            quiet(sfx.main, ["sfx.json", "--out", "audio/sfx", "--paid"])
            self.assertEqual([c[1]["text"] for c in fake.calls[2:]], ["Very soft airy whoosh, no impact, gentler"])

    def test_a_new_target_renormalises_without_regenerating(self):
        fake = FakeAudioApi()
        with workdir() as tmp, env(ELEVENLABS_API_KEY="test-key"), mock.patch.object(eleven, "request", fake):
            Path("sfx.json").write_text(json.dumps(SOUNDS))
            quiet(sfx.main, ["sfx.json", "--out", "audio/sfx", "--paid"])
            Path("music.json").write_text(json.dumps({"prompt": "Calm ambient bed", "music_length_ms": 3000}))
            quiet(music.main, ["music.json", "--out", "audio/music.mp3", "--paid"])
            quiet(sfx.main, ["sfx.json", "--out", "audio/sfx", "--target", "-30"])
            quiet(music.main, ["music.json", "--out", "audio/music.mp3", "--target", "-30"])
            self.assertEqual(len(fake.calls), 3)
            self.assertAlmostEqual(loudness.measure(tmp / "audio/sfx/bed.mp3")[0], -30.0, delta=1.0)
            self.assertAlmostEqual(loudness.measure(tmp / "audio/music.mp3")[0], -30.0, delta=1.0)

    def test_nothing_is_bought_without_the_users_yes(self):
        with workdir() as tmp, env(ELEVENLABS_API_KEY="test-key"), \
                mock.patch.object(eleven, "request", side_effect=AssertionError("asked the API")):
            Path("sfx.json").write_text(json.dumps(SOUNDS))
            Path("music.json").write_text(json.dumps({"prompt": "Calm ambient bed", "music_length_ms": 3000}))
            with self.assertRaisesRegex(SystemExit, "Nothing bought.* 2 sound effects, 4.2 seconds.*--paid"):
                quiet(sfx.main, ["sfx.json", "--out", "audio/sfx"])
            with self.assertRaisesRegex(SystemExit, "Nothing bought.* 3.0 seconds of music.*--paid"):
                quiet(music.main, ["music.json", "--out", "audio/music.mp3"])
            Path("music.json").write_text(json.dumps({"prompt": "Calm ambient bed"}))
            with self.assertRaisesRegex(SystemExit, "Nothing bought.* music of unknown length"):
                quiet(music.main, ["music.json", "--out", "audio/music.mp3"])
            for main, request in ((sfx.main, "sfx.json"), (music.main, "music.json")):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    main([request, "--pa"])
            self.assertFalse((tmp / "audio").exists())

    def test_a_name_that_leads_out_of_the_folder_is_refused(self):
        with workdir() as tmp, env(ELEVENLABS_API_KEY="test-key"):
            Path("sfx.json").write_text(json.dumps({"sounds": {"../x": {"prompt": "hum", "seconds": 1}}}))
            with self.assertRaisesRegex(SystemExit, "Not usable as a file name"):
                quiet(sfx.main, ["sfx.json", "--out", "audio/sfx"])
            self.assertFalse((tmp / "audio").exists())

    def test_dry_run_needs_no_key(self):
        with workdir(), env(ELEVENLABS_API_KEY=None, XI_API_KEY=None):
            Path("sfx.json").write_text(json.dumps(SOUNDS))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                sfx.main(["sfx.json", "--dry-run"])
        self.assertIn("2 of 2 sounds, 4.2 seconds to generate", out.getvalue())


class MusicTest(unittest.TestCase):
    def test_the_score_never_overwrites_a_segment(self):
        with workdir(), env(ELEVENLABS_API_KEY="test-key"), mock.patch.object(eleven, "request", side_effect=AssertionError("asked the API")):
            Path("audio").mkdir()
            Path("audio/timing.json").write_text(json.dumps({"intro1": {}, "Theme.raw": {}}))
            Path("music.json").write_text(json.dumps({"prompt": "Calm ambient bed", "music_length_ms": 3000}))
            with self.assertRaisesRegex(SystemExit, "Theme.raw and the score theme.mp3 would overwrite"):
                quiet(music.main, ["music.json", "--out", "audio/theme.mp3", "--paid"])
            with self.assertRaisesRegex(SystemExit, "Not usable as a file name"):
                quiet(music.main, ["music.json", "--out", "audio/caf\u00e9.mp3", "--paid"])
            with self.assertRaisesRegex(SystemExit, "raw take of other.mp3"):
                quiet(music.main, ["music.json", "--out", "audio/other.RAW.mp3", "--paid"])

    def test_prompt_request_is_generated_once_and_normalised(self):
        fake = FakeAudioApi()
        body = {"model_id": "music_v2_5", "prompt": "Calm ambient bed", "music_length_ms": 3000, "force_instrumental": True}
        with workdir() as tmp, env(ELEVENLABS_API_KEY="test-key"), mock.patch.object(eleven, "request", fake):
            Path("music.json").write_text(json.dumps(body))
            quiet(music.main, ["music.json", "--out", "audio/music.mp3", "--paid"])
            quiet(music.main, ["music.json", "--out", "audio/music.mp3"])
            self.assertEqual(len(fake.calls), 1)
            self.assertEqual(fake.calls[0][1], body)
            self.assertTrue((tmp / "audio/music.raw.mp3").exists())
            self.assertTrue(Path("music.json").exists(), "the request file is never overwritten")
            lufs, _ = loudness.measure(tmp / "audio/music.mp3")
            self.assertAlmostEqual(lufs, -23.0, delta=1.0)

    def test_composition_chunks_outside_api_limits_are_rejected(self):
        body = {"composition_plan": {"chunks": [{"text": "[Opening]", "duration_ms": 1000}]}}
        with workdir():
            Path("music.json").write_text(json.dumps(body))
            with self.assertRaises(SystemExit) as ctx:
                music.main(["music.json", "--dry-run"])
        self.assertIn("chunk 0 is 1000 ms", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
