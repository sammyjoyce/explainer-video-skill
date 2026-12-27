#!/usr/bin/env bash
# Usage: preflight.sh [manim|remotion|psychopomp|all]
# Checks the tools a pipeline needs before any paid generation. Never prints the API key.
# Exits 1 on any FAIL. WARN lines are worth fixing but don't block.
set -uo pipefail
want="${1:-all}"
fail=0
ok()   { echo "OK    $*"; }
warn() { echo "WARN  $*"; }
bad()  { echo "FAIL  $*"; fail=1; }
need() {
  local says
  command -v "$1" >/dev/null 2>&1 || { bad "$1 not found${3:+ ($3)}"; return; }
  if says=$("$1" "${2:---version}" 2>&1); then ok "$1: $(head -1 <<<"$says")"; else bad "$1 is there but doesn't run: $(tail -1 <<<"$says")"; fi
}
wants() { [ "$want" = all ] || [ "$want" = "$1" ]; }

need ffmpeg -version "brew install ffmpeg-full"
need ffprobe -version
need python3 --version
if command -v ffmpeg >/dev/null; then
  filters=$(ffmpeg -hide_banner -filters 2>/dev/null)
  for f in loudnorm ebur128 sidechaincompress amix afade alimiter silenceremove; do
    grep -q " $f " <<<"$filters" && ok "filter $f" || bad "ffmpeg lacks the $f filter"
  done
  grep -q ' drawtext ' <<<"$filters" && ok "filter drawtext" || warn "ffmpeg lacks drawtext: contact sheets carry no timestamps (brew install ffmpeg-full)"
  encoders=$(ffmpeg -hide_banner -encoders 2>/dev/null)
  grep -q libx264 <<<"$encoders" && ok "encoder libx264" || bad "ffmpeg lacks libx264"
fi

if [ -n "${ELEVENLABS_API_KEY:-}${XI_API_KEY:-}" ] || grep -Eqs "^ *(export +)?ELEVENLABS_API_KEY *= *[\"']?[^\"' #]" .env.local .env; then
  ok "ElevenLabs key present"
elif [ -n "${ELEVEN_API_KEY:-}" ]; then
  warn "ELEVEN_API_KEY is set but the scripts read ELEVENLABS_API_KEY. Paid steps will stop; the scratch voice works"
else
  warn "ELEVENLABS_API_KEY not set. Paid steps will stop; the scratch voice works"
fi
command -v grep >/dev/null && ok "grep" || bad "grep not found"
command -v say >/dev/null && ok "macOS say (free scratch voice)" || warn "no macOS say: narrate.py --provider say is unavailable"

if wants manim; then
  need manim --version "uv tool install manim, or nix build nixpkgs#manim on NixOS"
  if command -v fc-list >/dev/null; then
    fonts=$(fc-list : family)
    grep -qiE 'Avenir Next|Inter|Noto Sans' <<<"$fonts" && ok "a sans font for labels" || warn "no Avenir Next, Inter or Noto Sans; pick fonts from fc-list"
    grep -qiE 'Menlo|Noto Sans Mono|JetBrains Mono|SF Mono' <<<"$fonts" && ok "a monospace font for code" || warn "no Menlo or Noto Sans Mono"
  else
    warn "fc-list not found; cannot check fonts"
  fi
fi
if wants remotion; then
  need node --version
  need npx --version
fi
if wants psychopomp; then
  need cargo --version "curl https://sh.rustup.rs -sSf | sh"
  command -v bun >/dev/null && ok "bun (scripts/sheet.ts)" || warn "bun not found: psychopomp's scripts/sheet.ts needs it"
fi
exit $fail
