import contextlib
import hashlib
import io
import json
import shutil
import unittest
from pathlib import Path
from unittest import mock

from support import env, fake_tts_response, workdir

import eleven
import narrate

NO_KEYS = dict(ELEVENLABS_API_KEY=None, XI_API_KEY=None, ELEVEN_API_KEY=None, ELEVENLABS_VOICE_ID=None)


def write_script(segments, **extra):
    Path("script.json").write_text(json.dumps({"voice_id": "voice-x", **extra, "segments": segments}))


class FakeElevenLabs:
    def __init__(self):
        self.bodies = []

    def __call__(self, path, key, body=None, **_):
        assert key == "test-key"
        self.bodies.append(body)
        return fake_tts_response(body["text"], seconds=1.5 if "voice-y" in path else 1.0)


def run(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        narrate.main(["script.json", *args])
    return out.getvalue()


class NarrateTest(unittest.TestCase):
    def test_words_from_alignment_groups_characters_into_words(self):
        al = {"characters": list("Hi  you."), "character_start_times_seconds": [0, .1, .2, .3, .4, .5, .6, .7],
              "character_end_times_seconds": [.1, .2, .3, .4, .5, .6, .7, .8]}
        self.assertEqual(narrate.words_from_alignment(al),
                         [{"w": "Hi", "start": 0, "end": 0.2}, {"w": "you.", "start": 0.4, "end": 0.8}])

    def test_dry_run_counts_billable_characters_without_a_key(self):
        with workdir(), env(**NO_KEYS):
            write_script({"a": "Hello there.", "b": "Second line."})
            out = run("--dry-run")
        self.assertIn("2 of 2 segments to generate, 24 billable characters", out)

    def test_a_name_that_leads_out_of_the_folder_is_refused_before_anything_is_written(self):
        for name in ("../x", "a/b", "a\\b", ".hidden", "", "caf\u00e9", "cafe\u0301", "two words"):
            with self.subTest(name), workdir(), env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), \
                    mock.patch.object(eleven, "request", side_effect=AssertionError("asked the API")):
                write_script({"intro1": "Fine.", name: "Hello there."})
                with self.assertRaisesRegex(SystemExit, "Not usable as a file name"):
                    run()
                self.assertFalse(Path("audio").exists())

    def test_a_segment_never_takes_the_name_of_the_score(self):
        fake = FakeElevenLabs()
        with workdir(), env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), mock.patch.object(eleven, "request", fake):
            Path("audio").mkdir()
            Path("audio/theme.gen.json").write_text("{}")
            Path("audio/music.gen.json").write_text("{}")
            for name in ("music", "Music.RAW", "theme", "theme.raw"):
                write_script({name: "Hello."})
                with self.assertRaisesRegex(SystemExit, "would overwrite each other"):
                    run("--paid")
            write_script({"Intro": "One.", "intro": "Two."})
            with self.assertRaisesRegex(SystemExit, "one file on a Mac"):
                run("--paid")
            self.assertEqual((fake.bodies, sorted(p.name for p in Path("audio").iterdir())), ([], ["music.gen.json", "theme.gen.json"]))

    def test_nothing_is_bought_without_the_users_yes(self):
        with workdir(), env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), \
                mock.patch.object(eleven, "request", side_effect=AssertionError("asked the API")):
            write_script({"a": "Hello there.", "b": "Second line."})
            with self.assertRaisesRegex(SystemExit, "Nothing bought.* 24 characters of voice.*--paid"):
                run()
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                run("--pa")
            self.assertFalse(Path("audio").exists())

    def test_dry_run_works_before_a_voice_is_chosen(self):
        with workdir(), env(**NO_KEYS):
            Path("script.json").write_text(json.dumps({"voice_id": "<pick one>", "segments": {"a": "Hello there."}}))
            out = run("--dry-run")
        self.assertIn("1 of 1 segments to generate, 12 billable characters", out)
        self.assertIn("no voice set yet", out)

    def test_generates_once_then_reuses_the_cache_without_a_key(self):
        fake = FakeElevenLabs()
        with workdir() as tmp, env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), mock.patch.object(eleven, "request", fake):
            write_script({"a": "Hello there.", "b": "Watch the circle.", "c": "Done."})
            run("--paid")
            self.assertEqual(len(fake.bodies), 3)
            self.assertNotIn("previous_text", fake.bodies[0])
            self.assertEqual(fake.bodies[1]["previous_text"], "Hello there.")
            self.assertEqual(fake.bodies[1]["next_text"], "Done.")
            timing = json.loads((tmp / "audio" / "timing.json").read_text())
            self.assertEqual(list(timing), ["a", "b", "c"])
            self.assertAlmostEqual(timing["b"]["duration"], 1.0, delta=0.1)
            self.assertEqual([w["w"] for w in timing["b"]["words"]], ["Watch", "the", "circle."])

            with env(ELEVENLABS_API_KEY=None):
                run()
            self.assertEqual(len(fake.bodies), 3, "a fully cached run makes no requests and needs no key")

    def test_only_changed_or_redone_segments_regenerate(self):
        fake = FakeElevenLabs()
        with workdir(), env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), mock.patch.object(eleven, "request", fake):
            write_script({"a": "Hello there.", "b": "Watch the circle."})
            run("--paid")
            write_script({"a": "Hello there.", "b": "Watch the square."})
            run("--paid")
            self.assertEqual([b["text"] for b in fake.bodies[2:]], ["Watch the square."])
            run("--redo", "a", "--paid")
            self.assertEqual([b["text"] for b in fake.bodies[3:]], ["Hello there."])

    def test_returning_to_earlier_inputs_restores_the_paid_take(self):
        fake = FakeElevenLabs()
        with workdir() as tmp, env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), mock.patch.object(eleven, "request", fake):
            write_script({"a": "Hello there."})
            run("--paid")
            paid = (tmp / "audio" / "a.mp3").read_bytes()
            write_script({"a": "Hello there."}, voice_id="voice-y")
            run("--paid")
            write_script({"a": "Hello there."})
            self.assertIn("0 of 1 segments to generate, 0 billable characters", run("--dry-run"))
            self.assertIn("restored a", run())
            self.assertEqual(len(fake.bodies), 2)
            self.assertEqual((tmp / "audio" / "a.mp3").read_bytes(), paid)

    def test_two_segments_with_the_same_words_keep_a_recording_each(self):
        def request(path, key, body=None, **_):
            return fake_tts_response(body["text"], seconds=next(lengths))
        def audio():
            return [Path(f"audio/{k}.mp3").read_bytes() for k in ("a", "b")], json.loads(Path("audio/timing.json").read_text())
        for older in (False, True):   # older: one take for both, as before takes carried the name of their segment
            lengths = iter((1.0, 2.0, 3.0, 3.0))
            with self.subTest(older=older), workdir(), env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), mock.patch.object(eleven, "request", request):
                write_script({"a": "Again.", "b": "Again."})
                run("--paid")
                bought = audio()
                self.assertNotEqual(bought[0][0], bought[0][1])
                if older:
                    tag = bought[1]["a"]["hash"]
                    for end in ("mp3", "json"):
                        Path(f"audio/.takes/a.{tag}.{end}").unlink()
                        Path(f"audio/.takes/b.{tag}.{end}").rename(f"audio/.takes/{tag}.{end}")
                write_script({"a": "Again.", "b": "Again."}, voice_id="voice-z")
                run("--paid")
                write_script({"a": "Again.", "b": "Again."})
                run()   # without --paid, so nothing is bought
                self.assertEqual(audio(), bought)

    def test_an_older_cache_loses_no_recording_when_a_line_goes_or_a_run_breaks(self):
        fake = FakeElevenLabs()
        for change in ("line goes", "run breaks"):
            with self.subTest(change), workdir(), env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), mock.patch.object(eleven, "request", fake):
                write_script({"new": "Old text.", "a": "Again.", "b": "Again."})
                run("--paid")
                tag = json.loads(Path("audio/timing.json").read_text())["a"]["hash"]
                for take in Path("audio/.takes").glob("[ab].*"):
                    take.unlink()
                shutil.copyfile("audio/b.mp3", f"audio/.takes/{tag}.mp3")
                Path(f"audio/.takes/{tag}.json").write_text(json.dumps(json.loads(Path("audio/timing.json").read_text())["b"]))
                with Path("audio/a.mp3").open("ab") as f:
                    f.write(b"\0")   # so that the two recordings differ
                bought = Path("audio/a.mp3").read_bytes()
                if change == "line goes":
                    write_script({"new": "New text.", "b": "Again."})
                    run("--paid")
                else:
                    write_script({"new": "New text.", "a": "Again.", "b": "Again."}, voice_id="voice-z")
                    with mock.patch.object(eleven, "request", side_effect=[fake_tts_response("New text."), KeyboardInterrupt]), self.assertRaises(KeyboardInterrupt):
                        run("--paid")
                write_script({"new": "Old text.", "a": "Again.", "b": "Again."})
                run()
                self.assertEqual(Path("audio/a.mp3").read_bytes(), bought)

    def test_a_bought_take_survives_a_break_right_after_it(self):
        fake = FakeElevenLabs()
        with workdir(), env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), mock.patch.object(eleven, "request", fake):
            write_script({"a": "Hello there."})
            with mock.patch.object(narrate.loudness, "duration", side_effect=OSError("no ffprobe")), self.assertRaises(OSError):
                run("--paid")
            self.assertIn("restored a", run())
            self.assertEqual(len(fake.bodies), 1)
            self.assertAlmostEqual(json.loads(Path("audio/timing.json").read_text())["a"]["duration"], 1.0, delta=0.1)

    def test_a_redo_keeps_the_earlier_take_and_there_is_a_way_back(self):
        lengths = iter((1.0, 2.0, 3.0))
        def request(path, key, body=None, **_):
            return fake_tts_response(body["text"], seconds=next(lengths))
        with workdir(), env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), mock.patch.object(eleven, "request", request):
            write_script({"a": "Hello there."})
            run("--paid")
            clip, takes = Path("audio/a.mp3"), Path("audio/.takes")
            first = clip.read_bytes()
            for n in (1, 2):
                before = clip.read_bytes()
                run("--redo", "a", "--paid")
                tag = json.loads(Path("audio/timing.json").read_text())["a"]["hash"]
                self.assertEqual((takes / f"a.{tag}.{n}.mp3").read_bytes(), before)
            for end in ("mp3", "json"):   # the way back that audio.md gives
                (takes / f"a.{tag}.{end}").rename(takes / f"a.{tag}.3.{end}")
                (takes / f"a.{tag}.1.{end}").rename(takes / f"a.{tag}.{end}")
            clip.unlink()
            self.assertIn("restored a", run())
            self.assertEqual(clip.read_bytes(), first)
            self.assertAlmostEqual(json.loads(Path("audio/timing.json").read_text())["a"]["words"][-1]["end"], 1.0, delta=0.1)

    def test_the_order_of_the_settings_buys_nothing_again(self):
        fake = FakeElevenLabs()
        settings = {"stability": 0.5, "similarity_boost": 0.75, "style": 0.2}
        with workdir(), env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), mock.patch.object(eleven, "request", fake):
            write_script({"a": "Hello there."}, voice_settings=settings)
            run("--paid")
            older = hashlib.sha256(json.dumps(["Hello there.", "voice-x", narrate.DEFAULT_MODEL, settings]).encode()).hexdigest()[:16]
            timing = json.loads(Path("audio/timing.json").read_text())
            tag = timing["a"]["hash"]
            self.assertNotEqual(tag, older)
            for path in list(Path("audio/.takes").iterdir()):   # as an older version left it
                path.rename(path.with_name(path.name.replace(tag, older)))
            timing["a"]["hash"] = older
            Path("audio/timing.json").write_text(json.dumps(timing))
            write_script({"a": "Hello there."}, voice_settings=dict(reversed(settings.items())))
            self.assertIn("0 of 1 segments to generate", run("--dry-run"))
            Path("audio/a.mp3").unlink()
            self.assertIn("restored a", run())
            self.assertEqual(len(fake.bodies), 1)

    def test_renamed_segments_with_the_same_words_keep_their_own_recording(self):
        lengths = iter((1.0, 2.0, 3.0))
        def request(path, key, body=None, **_):
            return fake_tts_response(body["text"], seconds=next(lengths))
        for before, after in (("abc", "abz"), ("abc", "ayz"), ("abc", "xyz")):
            lengths = iter((1.0, 2.0, 3.0))
            with self.subTest(after), workdir(), env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), mock.patch.object(eleven, "request", request):
                write_script({k: "Again." for k in before})
                run("--paid")
                bought = [Path(f"audio/{k}.mp3").read_bytes() for k in before]
                write_script({k: "Again." for k in after})
                run()
                self.assertEqual([Path(f"audio/{k}.mp3").read_bytes() for k in after], bought)

    def test_a_rename_on_the_scratch_voice_mixes_up_no_paid_recordings(self):
        def request(path, key, body=None, **_):
            return fake_tts_response(body["text"], seconds=next(lengths))
        for one_by_one in (False, True):
            lengths = iter((1.0, 2.0, 3.0, 3.0))
            with self.subTest(one_by_one=one_by_one), workdir(), env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), mock.patch.object(eleven, "request", request):
                write_script({"b": "Again.", "a": "Again."})
                run("--paid")
                bought = [Path(f"audio/{k}.mp3").read_bytes() for k in "ba"]
                write_script({"x": "Again.", "y": "Again."}, voice_id="scratch")
                run("--paid")
                if one_by_one:
                    write_script({"x": "Again."})
                    run()
                write_script({"x": "Again.", "y": "Again."})
                run()
                self.assertEqual([Path(f"audio/{k}.mp3").read_bytes() for k in "xy"], bought)

    def test_a_renamed_clip_without_a_take_is_not_bought_again(self):
        fake = FakeElevenLabs()
        with workdir(), env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), mock.patch.object(eleven, "request", fake):
            write_script({"a": "Hello there."})
            run("--paid")
            shutil.rmtree("audio/.takes")
            write_script({"x": "Hello there."})
            self.assertIn("0 of 1 segments to generate", run("--dry-run"))
            run()
            self.assertEqual(len(fake.bodies), 1)

    def test_a_clip_changed_by_hand_is_kept_once(self):
        fake = FakeElevenLabs()
        with workdir(), env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), mock.patch.object(eleven, "request", fake):
            Path("audio").mkdir()
            Path("audio/b.mp3").write_bytes(b"a recording of the user's own")
            write_script({"a": "Hello there.", "b": "Second line."})
            run("--paid")
            timing = json.loads(Path("audio/timing.json").read_text())
            timing["a"]["words"][0]["start"] = 0.05
            Path("audio/timing.json").write_text(json.dumps(timing))
            edited = fake_tts_response("x", seconds=0.8)
            Path("audio/a.mp3").write_bytes(edited)
            for text in ("New words.", "Hello there.", "New words."):
                write_script({"a": text, "b": "Second line."})
                run("--paid")
            takes = {p.name: p.read_bytes() for p in Path("audio/.takes").glob("*.mp3")}
            self.assertEqual(list(takes.values()).count(edited), 1)
            self.assertIn(b"a recording of the user's own", takes.values())
            self.assertEqual(json.loads(Path(f"audio/.takes/a.{timing['a']['hash']}.1.json").read_text())["words"][0]["start"], 0.05)

    def test_a_reply_without_times_is_kept_and_gets_estimated_ones(self):
        reply = {**json.loads(fake_tts_response("Hello there.")), "alignment": None}
        with workdir(), env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), mock.patch.object(eleven, "request", return_value=json.dumps(reply)):
            write_script({"a": "Hello there."})
            run("--paid")
            self.assertEqual([w["w"] for w in json.loads(Path("audio/timing.json").read_text())["a"]["words"]], ["Hello", "there."])

    def test_an_empty_key_does_not_hide_the_real_one(self):
        for first, second in (("ELEVENLABS_API_KEY=", "ELEVENLABS_API_KEY=abc123"), ('ELEVENLABS_API_KEY=""', "export ELEVENLABS_API_KEY='abc123'"), ("", "ELEVENLABS_API_KEY=abc123 # mine")):
            with self.subTest(second), workdir(), env(**NO_KEYS):
                Path(".env.local").write_text(first)
                Path(".env").write_text(second)
                self.assertEqual(eleven.api_key(), "abc123")

    def test_a_renamed_segment_finds_its_take_again(self):
        fake = FakeElevenLabs()
        with workdir(), env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), mock.patch.object(eleven, "request", fake):
            write_script({"a": "Hello there."})
            run("--paid")
            write_script({"intro1": "Hello there."})
            self.assertIn("restored intro1", run())
            self.assertEqual(len(fake.bodies), 1)

    def test_retries_without_stitching_when_the_model_rejects_it(self):
        calls = []

        def picky(path, key, body=None, **_):
            calls.append(body)
            if "previous_text" in body or "next_text" in body:
                raise eleven.ElevenLabsError(path, 400, "previous_text is not supported for this model")
            return fake_tts_response(body["text"])

        with workdir(), env(**{**NO_KEYS, "ELEVENLABS_API_KEY": "test-key"}), mock.patch.object(eleven, "request", picky):
            write_script({"a": "One.", "b": "Two."})
            run("--paid")
        self.assertEqual([("next_text" in c or "previous_text" in c) for c in calls], [True, False, True, False])

    def test_missing_key_names_the_variable_the_scripts_read(self):
        with workdir(), env(**{**NO_KEYS, "ELEVEN_API_KEY": "wrong-name"}):
            write_script({"a": "Hello."})
            with self.assertRaises(SystemExit) as ctx:
                run("--paid")
        self.assertIn("ELEVEN_API_KEY is set, but these scripts read ELEVENLABS_API_KEY", str(ctx.exception))

    def test_key_is_read_from_a_dotenv_file(self):
        with workdir() as tmp, env(**NO_KEYS):
            (tmp / ".env.local").write_text('export ELEVENLABS_API_KEY="test-key"\n')
            self.assertEqual(eleven.api_key(), "test-key")

    @unittest.skipUnless(shutil.which("say"), "macOS say not available")
    def test_say_provider_makes_a_free_scratch_take(self):
        with workdir() as tmp, env(**NO_KEYS):
            write_script({"a": "This is a scratch take with seven words."})
            run("--provider", "say")
            timing = json.loads((tmp / "audio" / "timing.json").read_text())
        self.assertGreater(timing["a"]["duration"], 1.0)
        self.assertEqual(len(timing["a"]["words"]), 8)
        self.assertEqual(timing["a"]["words"][-1]["end"], timing["a"]["duration"])


if __name__ == "__main__":
    unittest.main()
