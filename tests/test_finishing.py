import subprocess
import unittest
from pathlib import Path

from support import SCRIPTS, fake_render, streams, tone, workdir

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
