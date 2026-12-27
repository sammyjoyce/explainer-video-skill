import os
import re
import subprocess
import unittest
from pathlib import Path

from support import ROOT, SCRIPTS, SKILL, workdir

DOCS = [ROOT / "README.md", *sorted(SKILL.rglob("*.md"))]


def stubs(folder, **scripts):
    folder.mkdir()
    for name, body in scripts.items():
        (folder / name).write_text(f"#!/bin/sh\n{body}\n")
        (folder / name).chmod(0o755)
    return {**os.environ, "PATH": f"{folder}:{os.environ['PATH']}"}


class SetupTest(unittest.TestCase):
    def test_a_setup_block_never_replaces_a_file_of_the_user(self):
        blocks = [(doc.name, b) for doc in DOCS for b in re.findall(r"^```sh\n(.*?)^```", doc.read_text(), re.S | re.M) if re.search(r"cp .*\$SKILL/assets", b)]
        self.assertGreater(len(blocks), 4)
        for doc, block in blocks:
            with self.subTest(doc), workdir() as tmp:
                path = stubs(tmp / "bin", npm="touch npm-ran", manim="exit 0")
                folder = re.search(r"mkdir (\S+) && cd", block)[1]
                for place in (Path("."), Path(folder)):
                    place.mkdir(exist_ok=True)
                    for name in ("package.json", "script.json", "scene.py", "narrated.py"):
                        (place / name).write_text("mine")
                block = re.sub(r"^SKILL=.*$", "", block, flags=re.M)
                subprocess.run(["bash", "-c", block], env={**path, "SKILL": str(SKILL)}, capture_output=True)
                for place in (Path("."), Path(folder)):
                    self.assertEqual({p.name: p.read_text() for p in place.iterdir() if p.is_file()},
                                     {n: "mine" for n in ("package.json", "script.json", "scene.py", "narrated.py")})

    def test_preflight_doubts_a_broken_tool_and_an_empty_key(self):
        with workdir() as tmp:
            path = {k: v for k, v in stubs(tmp / "bin", manim="echo ImportError; exit 1").items() if k not in ("ELEVENLABS_API_KEY", "XI_API_KEY", "ELEVEN_API_KEY")}
            def check():
                return subprocess.run(["bash", SCRIPTS / "preflight.sh", "manim"], env=path, capture_output=True, text=True)
            for line, found in (("ELEVENLABS_API_KEY=", False), ('export ELEVENLABS_API_KEY=""', False), ("ELEVENLABS_API_KEY=abc123", True), ('export ELEVENLABS_API_KEY="abc123"', True)):
                Path(".env").write_text(line + "\n")
                self.assertEqual("key present" in check().stdout, found, line)
            self.assertEqual(check().returncode, 1)
            self.assertIn("FAIL  manim is there but doesn't run: ImportError", check().stdout)
            self.assertNotIn("abc123", check().stdout)


if __name__ == "__main__":
    unittest.main()
