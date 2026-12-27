"""How every script writes. The new file is made beside its target and takes the target's place only when the work has
succeeded. What was paid for, or what a person may have edited, is kept under a number instead of being replaced."""
import base64
import contextlib
import hashlib
import itertools
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path


@contextlib.contextmanager
def replacing(*targets):
    """Gives a path to write to for each target. When the block ends without an error, they take the targets' places, all
    or none of them. Otherwise nothing changes."""
    targets = [Path(t) for t in targets]   # a link is replaced itself, and what it points to stays as it is
    folders = []
    try:
        for target in targets:
            target.parent.mkdir(parents=True, exist_ok=True)
            folders.append(Path(tempfile.mkdtemp(prefix=".new-", dir=target.parent)))
        news = [folder / target.name for folder, target in zip(folders, targets)]
        yield news[0] if len(news) == 1 else news
        _swap(news, targets)
    finally:
        _clear(folders)


def _swap(news, targets):
    if len(targets) == 1:
        return os.replace(news[0], targets[0])
    # The old versions lie in folders of their own, which go only when every target is whole again.
    folders = [Path(tempfile.mkdtemp(prefix=".old-", dir=target.parent)) for target in targets]
    olds = [folder / target.name for folder, target in zip(folders, targets)]
    try:
        for target, old in zip(targets, olds):
            if target.exists():
                try:
                    os.link(target, old)
                except OSError:   # a disk without links
                    shutil.copyfile(target, old)
        for new, target in zip(news, targets):
            os.replace(new, target)
    except BaseException:
        try:
            for new, target, old in zip(news, targets, olds):
                if not new.exists():   # it has taken the target's place
                    os.replace(old, target) if old.exists() else target.unlink(missing_ok=True)
        except OSError:
            print(f"The files could not be put back. The old versions are in {' and '.join(str(f) for f in folders)}.", file=sys.stderr)
            raise
        _clear(folders)
        raise
    _clear(folders)


def _clear(folders):
    for folder in folders:
        shutil.rmtree(folder, ignore_errors=True)


def write(target, data):
    with replacing(target) as new:
        new.write_bytes(data.encode() if isinstance(data, str) else data)


@contextlib.contextmanager
def rebuilding(target):
    """replacing(), for a file that is made anew on every run."""
    with replacing(target) as new:
        yield new
        keep_changed(target, new)


def keep_changed(target, new):
    """Call it before `new` replaces `target`. If the target is not as the last run left it, somebody changed it or put it
    there, and it gets a copy beside it: film.srt becomes film.1.srt."""
    target, record = Path(target), Path(target).parent / ".built.json"
    built = json.loads(record.read_text()) if record.exists() else {}
    if target.exists() and _digest(target) not in (_digest(new), built.get(target.name)):
        print(f"{target} was changed since it was made. That version is now {keep(target.parent, target)[0]}.")
    write(record, json.dumps({**built, target.name: _digest(new)}, indent=1))


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_paid(mp3, meta, audio, entry, earlier):
    """A bought clip and what is known about it. Both are first saved as one file, so that a break never leaves one without
    the other. The pair that was there is kept in the folder `earlier`, under a number."""
    paid = mp3.parent / f".{mp3.name}.paid"
    write(paid, json.dumps({"mp3": mp3.name, "meta": meta.name, "earlier": os.path.relpath(earlier, mp3.parent),
                            "audio": base64.b64encode(audio).decode(), "entry": entry}))
    _unpack(paid)


def _unpack(paid):
    d = json.loads(paid.read_text())
    mp3, meta = paid.parent / d["mp3"], paid.parent / d["meta"]
    audio = base64.b64decode(d["audio"])
    if not mp3.exists() or mp3.read_bytes() != audio:   # else a break came after this step, and the pair is kept already
        keep(paid.parent / d["earlier"], mp3, meta)
        write(mp3, audio)
    write(meta, json.dumps(d["entry"], indent=1))
    paid.unlink()


def recover(folder):
    """Finishes what a break left over in write_paid. Every script that buys calls it before it looks at what is there."""
    for paid in sorted(Path(folder).glob(".*.paid")):
        _unpack(paid)


def number(folder, *names):
    """The first number under which none of these names is taken: music.raw.mp3 becomes music.raw.1.mp3."""
    for n in itertools.count(1):
        numbered = [folder / f"{Path(name).stem}.{n}{Path(name).suffix}" for name in names]
        if not any(p.exists() for p in numbered):
            return numbered


def keep(folder, *paths):
    """Copies those of `paths` that exist to the same free number in `folder`, and returns the copies. The originals stay
    until something takes their place."""
    paths = [p for p in map(Path, paths) if p.exists()]
    copies = number(folder, *(p.name for p in paths)) if paths else []
    for path, copy in zip(paths, copies):
        write(copy, path.read_bytes())
    return copies
