"""ElevenLabs HTTP access shared by narrate.py, sfx.py and music.py. Standard library only."""
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.elevenlabs.io"
RETRY_CODES = (429, 500, 502, 503)


class ElevenLabsError(RuntimeError):
    def __init__(self, path, code, detail):
        super().__init__(f"ElevenLabs {path.split('?')[0]} HTTP {code}: {detail}")
        self.code = code
        self.detail = detail


def check_names(names):
    """Names of segments, sounds and scores become file names. Plain characters only: a Mac takes two spellings of an accented letter for one file."""
    bad = [n for n in names if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9._-]*", n)]
    if bad:
        raise SystemExit(f"Not usable as a file name: {', '.join(map(repr, bad))}. Use a-z, 0-9, - _ and . as in intro1.")
    twice = sorted({n for n in names if [m.lower() for m in names].count(n.lower()) > 1})
    if twice:
        raise SystemExit(f"{', '.join(twice)} are one file on a Mac, where upper and lower case don't differ. Rename one.")


def check_score(score, segments):
    """The score and the narration may share a folder. So no segment is named like the score or its raw take, the only copy of what was paid."""
    clash = [n for n in segments if n.lower() in (score.lower(), f"{score.lower()}.raw")]
    if clash:
        raise SystemExit(f"Segment {', '.join(clash)} and the score {score}.mp3 would overwrite each other. Rename the segment.")


def need_yes(paid, what):
    """No paid clip without the user's yes. A key that lies around is not one."""
    if not paid:
        raise SystemExit(f"Nothing bought. This would spend the user's ElevenLabs credits on {what}. "
                         "Ask them first, unless their request already allows it. After the yes, run it again with --paid.")


def api_key():
    """ELEVENLABS_API_KEY from the environment, XI_API_KEY, or a .env.local/.env file in the working directory."""
    key = os.environ.get("ELEVENLABS_API_KEY") or os.environ.get("XI_API_KEY") or _dotenv_key()
    if key:
        return key
    hint = " ELEVEN_API_KEY is set, but these scripts read ELEVENLABS_API_KEY." if os.environ.get("ELEVEN_API_KEY") else ""
    raise SystemExit("ELEVENLABS_API_KEY is not set." + hint)


def _dotenv_key():
    for name in (".env.local", ".env"):
        path = Path(name)
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            name_part, _, value = line.partition("=")
            if name_part.strip().removeprefix("export ").strip() == "ELEVENLABS_API_KEY":
                found = re.match(r"""\s*(?:"([^"]*)"|'([^']*)'|([^\s#"']*))""", value)
                if key := next(filter(None, found.groups()), None):
                    return key
    return None


def request(path, key, body=None, timeout=300, attempts=5):
    """POST `body` as JSON, or GET when `body` is None. Returns the response bytes and retries HTTP 429, 500, 502 and 503."""
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(API + path, data=data, headers={"xi-api-key": key, "Content-Type": "application/json"})
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                return response.read()
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:500]
            if e.code in RETRY_CODES and attempt < attempts - 1:
                time.sleep(2 ** attempt)
                continue
            raise ElevenLabsError(path, e.code, detail) from None
