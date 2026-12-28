#!/usr/bin/env python3
"""Structural checks for the explainer-videos skill. Exits 1 and lists every problem found.

Checks: frontmatter, SKILL.md length, links and anchors, every reference and script reachable
from SKILL.md, script flags named in the docs exist in the scripts, no block of commands that buys
right after its dry run or goes on after a server that never ends, placeholder voice IDs, no
command block that buys by surprise, no script that writes past files.py, no key-shaped strings or personal paths, and no private
terms in the working tree's text files.
Private terms are read from $EXPLAINER_PRIVATE_TERMS, by default
~/.config/explainer-video-skill/private-terms, one per line. The list never lives in the repo.
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "explainer-videos"
NAME = re.compile(r"^[a-z0-9-]{1,64}$")
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
FLAG = re.compile(r"(?<![\w-])--[a-z][a-z-]*")
SCRIPT_NAME = re.compile(r"\b([a-z_]+\.(?:py|sh))\b")
EXTERNAL_FLAGS = {"--disable_caching", "--codec", "--crf", "--no-audit", "--no-fund", "--loglevel", "--version",
                  "--help", "--noEmit", "--no-link", "--print-out-paths", "--release", "--prefix", "--depth",
                  "--filter", "--sparse", "--frames", "--props", "--concurrency", "--quiet"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", "media", "out"}
problems = []


def fail(msg):
    if msg not in problems:
        problems.append(msg)


def frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        fail("SKILL.md has no frontmatter")
        return {}
    fields = {}
    for line in m.group(1).splitlines():
        key, _, value = line.partition(":")
        value = value.strip()
        if ": " in value and not value.startswith('"'):
            fail(f"frontmatter {key} has an unquoted colon; quote the value or YAML breaks")
        fields[key.strip()] = value.strip('"')
    return fields


def slug(heading):
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def check_links(doc):
    text = doc.read_text()
    anchors = {slug(h) for h in re.findall(r"^#+ (.+)$", text, re.M)}
    for target in LINK.findall(text):
        if target.startswith(("http://", "https://", "mailto:")):
            continue
        path, _, anchor = target.partition("#")
        dest = (doc.parent / path).resolve() if path else doc
        if not dest.exists():
            fail(f"{doc.relative_to(ROOT)}: link to missing {target}")
        elif not dest.resolve().is_relative_to(SKILL.resolve()) and doc.is_relative_to(SKILL):
            fail(f"{doc.relative_to(ROOT)}: link leaves the skill folder: {target}")
        elif anchor and dest == doc and anchor not in anchors:
            fail(f"{doc.relative_to(ROOT)}: no heading for #{anchor}")


def check_flags(doc, scripts):
    in_code = False
    for n, line in enumerate(doc.read_text().splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_code = not in_code
            continue
        for span in [line] if in_code or line.startswith("|") else re.findall(r"`([^`]+)`", line):
            named = [s for s in SCRIPT_NAME.findall(span) if s in scripts]
            for flag in set(FLAG.findall(span)) - EXTERNAL_FLAGS if named else ():
                if not any(flag in scripts[s] for s in named):
                    fail(f"{doc.relative_to(ROOT)}:{n}: {flag} is not a flag of {', '.join(named)}")


def check_blocks(doc):
    """No command block buys by surprise (a film crate names its media mode, a retake doesn't stand below a first purchase) or goes on after a failed render."""
    for n, block in enumerate(re.findall(r"^```\w*\n(.*?)^```", doc.read_text(), re.S | re.M), 1):
        paid = [line for line in block.splitlines() if "--paid" in line and not line.startswith("#")]
        if len(paid) > 1 and any("--redo" in line for line in paid):
            fail(f"{doc.relative_to(ROOT)}, block {n}: a paid retake stands below another purchase; give it a block of its own")
        for step in re.sub(r"&&\n", "&& ", block).splitlines():
            if re.search(r"\bcp .*\$SKILL/assets", step) and not re.search(r"\bmkdir [^-\s]\S* && cd ", step):
                fail(f"{doc.relative_to(ROOT)}, block {n}: the starter is copied without a new folder made in the same `&&` chain, so it can replace the user's files")
        for line in block.splitlines():
            if re.search(r"\|\| tail\b", line):
                fail(f"{doc.relative_to(ROOT)}, block {n}: `|| tail` hides a failed render, and the next lines take the old film; write `|| {{ tail ...; false; }}`")
            if re.search(r"\bnpx skills add\b", line) and doc.is_relative_to(SKILL):
                fail(f"{doc.relative_to(ROOT)}, block {n}: `npx skills add` fetches instructions nobody has read; pin a commit")
            if re.search(r"\s#[^\"]*'", line) or re.match(r"#[^']*'[^']*$", line):
                fail(f"{doc.relative_to(ROOT)}, block {n}: an apostrophe in a comment opens a quote in an interactive zsh; write it without")
            if re.search(r"&&\s+#", line):
                fail(f"{doc.relative_to(ROOT)}, block {n}: a comment after `&&` is a command in an interactive zsh; put it above the block")
            if re.search(r"cargo run -p\W+(psychopomp-\$|<scene)", line) and "PSYCHOPOMP_MEDIA=" not in line:
                fail(f"{doc.relative_to(ROOT)}, block {n}: `cargo run` of a film crate without PSYCHOPOMP_MEDIA buys clips")


PAID = re.compile(r"--paid\b|PSYCHOPOMP_MEDIA=apply")


def check_steps(doc):
    """An agent runs a whole block in one go, so a block must not go on past a point where it has to look or wait."""
    text = doc.read_text()
    for m in re.finditer(r"^```(?:sh|bash)\n(.*?)^```", text, re.S | re.M):
        at = f"{doc.relative_to(ROOT)}:{text.count(chr(10), 0, m.start()) + 1}"
        steps = [s.strip() for line in m[1].splitlines() for s in line.split("#")[0].split("&&") if s.strip()]
        asks = [s for s in steps if re.search(r"--dry-run|--list-voices|PSYCHOPOMP_MEDIA=plan", s)]
        if asks and any(PAID.search(s) for s in steps):
            fail(f"{at}: the question (price or voice) and the purchase share a block, so nobody reads the answer first; split it")
        studio = [i for i, s in enumerate(steps) if "npm run studio" in s]
        if studio and len(steps) > 1:
            fail(f"{at}: `npm run studio` never ends, so nothing after it runs; give it a block of its own")


def check_writes(script):
    """Scripts write through files.py, so that a failed run changes nothing and nothing paid is replaced."""
    for n, line in enumerate(script.read_text().splitlines(), 1):
        if re.search(r"\.(write_text|write_bytes|unlink|rename)\(|\bshutil\.(copy|move|rmtree)|\bos\.(remove|replace|rename|unlink)", line):
            fail(f"{script.relative_to(ROOT)}:{n}: writes past files.py; use files.write, files.replacing or files.keep")


def check_private_terms():
    terms_file = Path(os.environ.get("EXPLAINER_PRIVATE_TERMS", Path.home() / ".config/explainer-video-skill/private-terms"))
    if not terms_file.exists():
        print(f"check_skill: no private-terms file at {terms_file}, so private terms were not checked")
        return
    terms = [t.strip().lower() for t in terms_file.read_text().splitlines() if t.strip() and not t.startswith("#")]
    pattern = re.compile(r"\b(?:" + "|".join(re.escape(t) for t in terms) + r")\b", re.I)
    for path in ROOT.rglob("*"):
        if path.is_dir() or SKIP_DIRS & set(path.relative_to(ROOT).parts):
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            m = pattern.search(line)
            if m:
                fail(f"{path.relative_to(ROOT)}:{n}: private term {m.group(0)!r}")


def main():
    skill_md = SKILL / "SKILL.md"
    text = skill_md.read_text()
    fm = frontmatter(text)
    if not NAME.match(fm.get("name", "")) or fm.get("name") != SKILL.name:
        fail(f"frontmatter name {fm.get('name')!r} must match the folder name {SKILL.name!r}")
    if not 0 < len(fm.get("description", "")) <= 1024:
        fail("frontmatter description must be 1 to 1024 characters")
    if len(text.splitlines()) > 500:
        fail(f"SKILL.md is {len(text.splitlines())} lines; keep it under 500")

    docs = [skill_md, *sorted((SKILL / "references").glob("*.md")), ROOT / "README.md"]
    scripts = {p.name: p.read_text() for p in (SKILL / "scripts").iterdir() if p.suffix in (".py", ".sh")}
    for doc in docs:
        if doc.exists():
            check_links(doc)
            check_flags(doc, scripts)
            check_blocks(doc)
            check_steps(doc)
    for script in (SKILL / "scripts").glob("*.py"):
        if script.name != "files.py":
            check_writes(script)
    linked = {(skill_md.parent / t.partition("#")[0]).resolve() for t in LINK.findall(text)}
    for ref in (SKILL / "references").glob("*.md"):
        if ref.resolve() not in linked:
            fail(f"references/{ref.name} is not linked from SKILL.md")
    for name in scripts:
        if name not in text:
            fail(f"scripts/{name} is not mentioned in SKILL.md")
    for path in SKILL.rglob("*.json"):
        for voice in re.findall(r'"voice_id"\s*:\s*"([^"]*)"', path.read_text()):
            if not voice.startswith("<"):
                fail(f"{path.relative_to(ROOT)}: voice_id must be a <placeholder>, found a real-looking value")
    if re.search(r'(?<!\\")\$\{EXPLAINER_SKILL', (SKILL / "assets/remotion/package.json").read_text()):
        fail("assets/remotion/package.json: a skill folder with a space in its path breaks an unquoted ${EXPLAINER_SKILL}; quote it")
    for path in ROOT.rglob("*"):
        if path.is_file() and not SKIP_DIRS & set(path.relative_to(ROOT).parts):
            try:
                body = path.read_text()
            except UnicodeDecodeError:
                continue
            if re.search(r"\bsk_[a-f0-9]{20,}", body) or re.search(r"/Users/[a-z]|/home/[a-z]", body):
                fail(f"{path.relative_to(ROOT)}: looks like a key or a personal path")
    check_private_terms()

    for p in problems:
        print(p)
    print(f"check_skill: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
