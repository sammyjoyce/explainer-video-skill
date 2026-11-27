import base64
import contextlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "explainer-videos"
SCRIPTS = SKILL / "scripts"
sys.path.insert(0, str(SCRIPTS))


def tone(path, seconds=1.0, freq=440, gain_db=0.0):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={seconds}",
                    "-af", f"volume={gain_db}dB", "-ar", "44100", "-b:a", "128k", str(path)], check=True)
    return Path(path)


def fake_render(path, seconds=4.0, gain_db=-12.0):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc2=size=640x360:rate=30:duration={seconds}",
                    "-f", "lavfi", "-i", f"sine=frequency=330:duration={seconds}", "-af", f"volume={gain_db}dB",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True)
    return Path(path)


def streams(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return [(s["codec_type"], s["codec_name"]) for s in json.loads(out)["streams"]]


def fake_tts_response(text, seconds=1.0):
    with tempfile.TemporaryDirectory() as tmp:
        audio = tone(Path(tmp) / "take.mp3", seconds).read_bytes()
    step = seconds / max(len(text), 1)
    return json.dumps({"audio_base64": base64.b64encode(audio).decode(), "alignment": {
        "characters": list(text),
        "character_start_times_seconds": [i * step for i in range(len(text))],
        "character_end_times_seconds": [(i + 1) * step for i in range(len(text))]}}).encode()


@contextlib.contextmanager
def workdir():
    old = os.getcwd()
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        try:
            yield Path(tmp)
        finally:
            os.chdir(old)


@contextlib.contextmanager
def env(**values):
    saved = {k: os.environ.get(k) for k in values}
    try:
        for k, v in values.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
