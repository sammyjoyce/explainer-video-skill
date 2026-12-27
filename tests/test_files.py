"""One rule for every script: a run that fails changes nothing, and nothing paid or edited is replaced without a copy."""
import contextlib
import io
import json
import os
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

from support import SCRIPTS, env, fake_render, fake_tts_response, streams, tone, workdir
from test_finishing import SRT, sh
from test_sfx_music import SOUNDS, FakeAudioApi, quiet

import eleven
import files
import finish
import music
import narrate
import sfx

# Leaves half a file where the real one would write its result, and fails. Measuring still works.
BROKEN = """#!/bin/sh
for last; do :; done
[ "$last" = - ] || [ "$last" = -filters ] && exec {ffmpeg} "$@"
echo half > "$last"
exit 1
"""


def everything(folder):
    return {str(p.relative_to(folder)): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


class WritingTest(unittest.TestCase):
    def test_a_failed_run_changes_nothing(self):
        with workdir() as tmp, env(ELEVENLABS_API_KEY="test-key"), mock.patch.object(eleven, "request", FakeAudioApi()):
            Path("sfx.json").write_text(json.dumps(SOUNDS))
            Path("music.json").write_text(json.dumps({"prompt": "Calm ambient bed", "music_length_ms": 3000}))
            quiet(sfx.main, ["sfx.json", "--out", "audio/sfx", "--paid"])
            quiet(music.main, ["music.json", "--out", "audio/music.mp3", "--paid"])
            fake_render("render.mp4", seconds=3)
            Path("render.srt").write_text(SRT)
            for name in ("film.mp4", "film.srt", "sheet.png"):
                Path(name).write_text("from before")
            shutil.copyfile("render.mp4", "finished.mp4")
            ffmpeg = shutil.which("ffmpeg")
            (tmp / "bin").mkdir()
            (tmp / "bin/ffmpeg").write_text(BROKEN.format(ffmpeg=ffmpeg))
            (tmp / "bin/ffmpeg").chmod(0o755)
            before = everything(tmp)
            commands = [("python3", "sfx.py", "sfx.json", "--out", "audio/sfx", "--target", "-30"), ("python3", "music.py", "music.json", "--out", "audio/music.mp3", "--target", "-30"),
                        ("python3", "finish.py", "render.mp4", "film.mp4"), ("python3", "finish.py", "render.mp4", "film.mp4", "--music", "audio/music.mp3"),
                        ("bash", "master.sh", "finished.mp4"), ("bash", "contact_sheet.sh", "render.mp4", "sheet.png")]
            with env(PATH=f"{tmp / 'bin'}:{os.environ['PATH']}", PYTHONDONTWRITEBYTECODE="1"):
                for tool, script, *args in commands:
                    with self.subTest(script):
                        self.assertNotEqual(sh(tool, SCRIPTS / script, *args).returncode, 0)
                        self.assertEqual(everything(tmp), before)

    def test_finish_keeps_corrected_captions(self):
        with workdir() as tmp:
            fake_render("render.mp4", seconds=3)
            Path("render.srt").write_text(SRT)
            finish = ("python3", SCRIPTS / "finish.py", "render.mp4", "film.mp4")
            self.assertEqual(sh(*finish).returncode, 0)
            Path("film.srt").write_text(SRT.replace("circle", "square"))
            before = everything(tmp)
            r = sh(*finish, "--music", "none.mp3")
            self.assertEqual((r.returncode, everything(tmp)), (1, before))
            self.assertIn("there is no none.mp3", r.stderr)
            self.assertIn("is now film.1.srt", sh(*finish).stdout)
            self.assertNotIn("is now", sh(*finish).stdout)
            self.assertEqual((Path("film.srt").read_text(), Path("film.1.srt").read_text()), (SRT, SRT.replace("circle", "square")))
            self.assertNotEqual(sh(*finish[:3], "render.mp4").returncode, 0)

    def test_the_sound_lasts_as_long_as_the_picture(self):
        with workdir():
            fake_render("long.mp4", seconds=6)
            sh("ffmpeg", "-v", "error", "-i", "long.mp4", "-t", "2", "-vn", "-c", "copy", "voice.m4a")
            sh("ffmpeg", "-v", "error", "-i", "long.mp4", "-i", "voice.m4a", "-map", "0:v", "-map", "1:a", "-c", "copy", "render.mp4")   # as Manim leaves it
            tone("music.mp3", seconds=1, freq=220)
            for music_bed in ((), ("--music", "music.mp3")):
                self.assertEqual(sh("python3", SCRIPTS / "finish.py", "render.mp4", "film.mp4", *music_bed).returncode, 0)
                lengths = sh("ffprobe", "-v", "error", "-show_entries", "stream=duration", "-of", "csv=p=0", "film.mp4").stdout.split()
                self.assertEqual(streams("film.mp4"), [("video", "h264"), ("audio", "aac")])
                self.assertAlmostEqual(float(lengths[0]), float(lengths[1]), delta=0.1)

    def test_a_paid_clip_stays_when_a_new_one_is_bought(self):
        with workdir(), env(ELEVENLABS_API_KEY="test-key"), mock.patch.object(eleven, "request", FakeAudioApi()):
            Path("sfx.json").write_text(json.dumps(SOUNDS))
            Path("music.json").write_text(json.dumps({"prompt": "Calm ambient bed", "music_length_ms": 3000}))
            Path("audio/sfx").mkdir(parents=True)
            for own in ("audio/music.mp3", "audio/sfx/bed.mp3"):
                Path(own).write_text("the user's own")
            quiet(sfx.main, ["sfx.json", "--out", "audio/sfx", "--paid"])
            quiet(music.main, ["music.json", "--out", "audio/music.mp3", "--paid"])
            for own in ("audio/music.1.mp3", "audio/sfx/bed.1.mp3"):
                self.assertEqual(Path(own).read_text(), "the user's own")
            for n in (1, 2):
                old = {p: Path(p).read_bytes() for p in ("audio/sfx/raw/bed.mp3", "audio/sfx/raw/bed.json", "audio/music.raw.mp3", "audio/music.gen.json")}
                quiet(sfx.main, ["sfx.json", "--out", "audio/sfx", "--redo", "bed", "--paid"])
                quiet(music.main, ["music.json", "--out", "audio/music.mp3", "--redo", "--paid"])
                kept = (f"audio/sfx/raw/.takes/bed.{n}.mp3", f"audio/sfx/raw/.takes/bed.{n}.json", f"audio/.takes/music.raw.{n}.mp3", f"audio/.takes/music.gen.{n}.json")
                self.assertEqual([Path(p).read_bytes() for p in kept], list(old.values()))

    def test_a_clip_changed_by_hand_is_kept_and_an_untouched_one_is_not(self):
        with workdir(), env(ELEVENLABS_API_KEY="test-key"), mock.patch.object(eleven, "request", FakeAudioApi()):
            Path("sfx.json").write_text(json.dumps(SOUNDS))
            Path("music.json").write_text(json.dumps({"prompt": "Calm ambient bed", "music_length_ms": 3000}))
            def both(target):
                quiet(sfx.main, ["sfx.json", "--out", "audio/sfx", "--target", target, "--paid"])
                quiet(music.main, ["music.json", "--out", "audio/music.mp3", "--target", target, "--paid"])
            for target in ("-23", "-23", "-30", "-20"):
                both(target)
            self.assertEqual([p.name for p in Path("audio").rglob("*.1.*")], [])
            for clip in ("audio/sfx/bed", "audio/music"):
                Path(f"{clip}.mp3").write_text("trimmed by hand")
            both("-20")
            both("-23")
            for clip in ("audio/sfx/bed", "audio/music"):
                self.assertEqual(Path(f"{clip}.1.mp3").read_text(), "trimmed by hand")
                self.assertFalse(Path(f"{clip}.2.mp3").exists())

    def test_a_break_at_any_write_after_buying_buys_nothing_again(self):
        script = {"voice_id": "voice-x", "segments": {"a": "Hello there."}}
        runs = {"sfx": (sfx.main, ["sfx.json", "--out", "audio/sfx"]), "music": (music.main, ["music.json", "--out", "audio/music.mp3"]), "narrate": (narrate.main, ["script.json"])}
        for name, (main, args) in runs.items():
            for step in range(1, 20):
                api = mock.Mock(side_effect=lambda path, key, body=None, **_: fake_tts_response(body["text"]) if "speech/" in path else tone("x.mp3").read_bytes())
                with self.subTest(name, step=step), workdir(), env(ELEVENLABS_API_KEY="test-key"), mock.patch.object(eleven, "request", api):
                    Path("sfx.json").write_text(json.dumps({"sounds": {"bed": SOUNDS["sounds"]["bed"]}}))
                    Path("music.json").write_text(json.dumps({"prompt": "Calm ambient bed", "music_length_ms": 3000}))
                    Path("script.json").write_text(json.dumps(script))
                    real, done = os.replace, []
                    def breaks(old, new):
                        if api.called:
                            done.append(new)
                            if len(done) == step + 1:   # the first write after buying is the one that saves the clip
                                raise KeyboardInterrupt
                        return real(old, new)
                    with mock.patch.object(os, "replace", breaks):
                        try:
                            quiet(main, [*args, "--paid"])
                            break
                        except KeyboardInterrupt:
                            pass
                    quiet(main, args)
                    self.assertEqual(api.call_count, 1)
            self.assertGreater(step, 2)

    def test_film_and_captions_change_together(self):
        for step in range(1, 20):
            with self.subTest(step=step), workdir() as tmp:
                fake_render("render.mp4", seconds=1)
                Path("render.srt").write_text(SRT)
                Path("film.mp4").write_text("from before")
                Path("real.srt").write_text("corrected by hand")
                Path("film.srt").symlink_to("real.srt")
                real, done = os.replace, []
                def breaks(old, new):
                    done.append(new)
                    if len(done) == step:
                        raise OSError("disk full")
                    return real(old, new)
                with mock.patch.object(sys, "argv", ["finish.py", "render.mp4", "film.mp4"]), mock.patch.object(os, "replace", breaks):
                    try:
                        quiet(finish.main)
                        break
                    except OSError:
                        pass
                self.assertEqual((Path("film.mp4").read_bytes(), Path("film.srt").read_text()), (b"from before", "corrected by hand"))
                self.assertEqual([p.name for p in tmp.iterdir() if p.name.startswith((".new", ".old"))], [])
        with self.subTest("whole"):
            self.assertGreater(step, 3)

    def test_the_old_versions_stay_when_even_the_way_back_fails(self):
        with workdir() as tmp:
            for name in ("film.mp4", "film.srt"):
                Path(name).write_text(f"old {name}")
            real, done = os.replace, []
            def full(old, new):
                done.append(new)
                if len(done) > 1:
                    raise OSError("disk full")
                return real(old, new)
            err = io.StringIO()
            with mock.patch.object(os, "replace", full), contextlib.redirect_stderr(err), self.assertRaises(OSError):
                with files.replacing("film.mp4", "film.srt") as news:
                    for new in news:
                        new.write_text("new")
            self.assertEqual([p.read_text() for p in tmp.glob(".old-*/film.mp4")], ["old film.mp4"])
            self.assertIn(".old-", err.getvalue())

    def test_an_edited_file_behind_a_link_is_kept(self):
        with workdir():
            fake_render("render.mp4", seconds=1)
            Path("render.srt").write_text(SRT)
            Path("real.srt").write_text("corrected by hand")
            Path("film.srt").symlink_to("real.srt")
            self.assertEqual(sh("python3", SCRIPTS / "finish.py", "render.mp4", "film.mp4").returncode, 0)
            self.assertEqual([Path(p).read_text() for p in ("film.1.srt", "film.srt", "real.srt")], ["corrected by hand", SRT, "corrected by hand"])

    def test_a_sound_never_takes_the_place_of_a_segment_or_the_score(self):
        with workdir(), env(ELEVENLABS_API_KEY="test-key"), mock.patch.object(eleven, "request", side_effect=AssertionError("asked the API")):
            Path("audio").mkdir()
            Path("audio/timing.json").write_text(json.dumps({"Whoosh": {}}))
            Path("audio/theme.gen.json").write_text("{}")
            for name in ("whoosh", "theme", "Theme.raw"):
                Path("sfx.json").write_text(json.dumps({"sounds": {name: {"prompt": "hum", "seconds": 1}}}))
                with self.assertRaisesRegex(SystemExit, "a folder of their own"):
                    quiet(sfx.main, ["sfx.json", "--out", "audio", "--paid"])

    def test_what_a_link_points_to_is_never_changed(self):
        with workdir():
            Path("takes").mkdir()
            Path("takes/paid.mp3").write_text("paid")
            Path("intro.mp3").symlink_to("takes/paid.mp3")
            files.write("intro.mp3", "scratch")
            self.assertEqual((Path("intro.mp3").read_text(), Path("takes/paid.mp3").read_text()), ("scratch", "paid"))


if __name__ == "__main__":
    unittest.main()
