import os
import shutil
import subprocess
import unittest
from pathlib import Path

from support import SCRIPTS, env, fake_render, streams, tone, workdir

import loudness

SRT = "1\n00:00:00,500 --> 00:00:02,000\nHello there.\n\n2\n00:00:02,100 --> 00:00:03,500\nWatch the circle.\n"


def sh(*cmd):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True)


class FinishingTest(unittest.TestCase):
    def test_finish_then_master_then_verify(self):
        with workdir() as tmp:
            src = fake_render(tmp / "Explainer.mp4", seconds=4)
            (tmp / "Explainer.srt").write_text(SRT)
            tone(tmp / "music.mp3", seconds=2, freq=220, gain_db=-6)

            r = sh("python3", SCRIPTS / "finish.py", src, tmp / "film.mp4", "--music", tmp / "music.mp3")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(streams(tmp / "film.mp4"), [("video", "h264"), ("audio", "aac"), ("subtitle", "mov_text")])
            self.assertTrue((tmp / "film.srt").exists())

            r = sh("bash", SCRIPTS / "master.sh", tmp / "film.mp4")
            self.assertEqual(r.returncode, 0, r.stderr)
            lufs, peak = loudness.measure(tmp / "film.mp4")
            self.assertAlmostEqual(lufs, -16.0, delta=0.5)
            self.assertLessEqual(peak, -1.0)
            self.assertIn(("subtitle", "mov_text"), streams(tmp / "film.mp4"), "master keeps the caption track")

            (tmp / "render.log").write_text("SEG intro1 0.00\n")
            r = sh("bash", SCRIPTS / "verify.sh", tmp / "film.mp4", tmp / "render.log")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("FAIL", r.stdout)

    def test_verify_fails_an_unmastered_render_with_sync_overruns(self):
        with workdir() as tmp:
            src = fake_render(tmp / "raw.mp4", seconds=3, gain_db=-30)
            (tmp / "render.log").write_text("SYNC intro1: overran by 0.40s\n")
            r = sh("bash", SCRIPTS / "verify.sh", src, tmp / "render.log")
            self.assertEqual(r.returncode, 1)
            self.assertIn("FAIL  integrated loudness", r.stdout)
            self.assertIn("FAIL  no SYNC lines", r.stdout)

    def test_master_leaves_other_films_alone(self):
        with workdir() as tmp:
            film = fake_render(tmp / "film.mp4", seconds=3)
            (tmp / "film.master.mp4").write_bytes(b"another cut")
            r = sh("bash", SCRIPTS / "master.sh", film)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual((tmp / "film.master.mp4").read_bytes(), b"another cut")
            self.assertEqual(sorted(p.name for p in tmp.iterdir()), ["film.master.mp4", "film.mp4"])
            before = film.read_bytes()
            (tmp / "ffmpeg").write_text("#!/bin/sh\ncase \"$*\" in *-movflags*) exit 1;; esac\nexec " + shutil.which("ffmpeg") + " \"$@\"\n")
            (tmp / "ffmpeg").chmod(0o755)
            with env(PATH=f"{tmp}:{os.environ['PATH']}"):
                self.assertNotEqual(sh("bash", SCRIPTS / "master.sh", film).returncode, 0)
            self.assertEqual(film.read_bytes(), before, "a failed pass keeps the film")
            self.assertEqual(sorted(p.name for p in tmp.iterdir()), ["ffmpeg", "film.master.mp4", "film.mp4"])

    def test_each_tile_shows_the_moment_its_time_names(self):
        with workdir() as tmp:
            # The picture gets brighter by 20 steps a second, so its brightness is a clock.
            sh("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:size=64x36:rate=30:duration=12,format=gray,geq=lum='T*20'",
               "-c:v", "libx264", "-crf", "1", "-color_range", "pc", tmp / "clock.mp4")
            r = sh("bash", SCRIPTS / "contact_sheet.sh", tmp / "clock.mp4", tmp / "sheet.png", 3, 2)
            self.assertEqual(r.returncode, 0, r.stderr)
            for k in range(6):   # 6 tiles over 12 s: 0, 2, 4, 6, 8, 10 s
                x, y = k % 3 * 644 + 400, k // 3 * 364 + 250
                shade = subprocess.run(["ffmpeg", "-v", "error", "-i", str(tmp / "sheet.png"), "-vf", f"crop=16:16:{x}:{y},format=gray,scale=1:1", "-f", "rawvideo", "-"], capture_output=True).stdout[0]
                self.assertAlmostEqual(shade / 20, 2 * k, delta=0.5, msg=f"tile {k}")

    def test_a_contact_sheet_never_replaces_the_film(self):
        with workdir() as tmp:
            film = fake_render(tmp / "film.mp4", seconds=1)
            before = film.read_bytes()
            (tmp / "link.png").symlink_to(film)
            for out in ("film.mp4", "other.mp4", "sheet", "link.png"):
                self.assertNotEqual(sh("bash", SCRIPTS / "contact_sheet.sh", film, tmp / out).returncode, 0, out)
            self.assertEqual((film.read_bytes(), sorted(p.name for p in tmp.iterdir())), (before, ["film.mp4", "link.png"]))
            self.assertEqual(sh("bash", SCRIPTS / "contact_sheet.sh", film, tmp / "review/sheet.png").returncode, 0)

    def test_a_film_that_can_not_be_measured_afterwards_stays(self):
        with workdir() as tmp:
            film = fake_render(tmp / "film.mp4", seconds=1)
            before = film.read_bytes()
            (tmp / "ffmpeg").write_text("#!/bin/sh\ncase \"$*\" in *peak=true*) exit 1;; esac\nexec " + shutil.which("ffmpeg") + " \"$@\"\n")
            (tmp / "ffmpeg").chmod(0o755)
            with env(PATH=f"{tmp}:{os.environ['PATH']}"):
                self.assertNotEqual(sh("bash", SCRIPTS / "master.sh", film).returncode, 0)
            self.assertEqual(film.read_bytes(), before)

    def test_contact_sheet_tiles_frames(self):
        with workdir() as tmp:
            src = fake_render(tmp / "draft.mp4", seconds=3)
            r = sh("bash", SCRIPTS / "contact_sheet.sh", src, tmp / "sheet-1.png", 3, 2)
            self.assertEqual(r.returncode, 0, r.stderr)
            size = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0",
                                   str(tmp / "sheet-1.png")], capture_output=True, text=True).stdout.strip()
            self.assertEqual(size, f"{3 * 640 + 4 * 2},{2 * 360 + 4 * 1}")


if __name__ == "__main__":
    unittest.main()
