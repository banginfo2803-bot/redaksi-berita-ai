#!/usr/bin/env bash
# Pasang tim redaksi ke ~/.claude supaya semua path di skill dan agent berfungsi.
# Aman dijalankan berulang kali. Dipakai di komputer sendiri maupun sesi cloud terjadwal.
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
mkdir -p ~/.claude/skills ~/.claude/agents
for s in "$ROOT"/.claude/skills/*/; do n=$(basename "$s"); rm -rf ~/.claude/skills/"$n"; ln -s "$ROOT/.claude/skills/$n" ~/.claude/skills/"$n"; done
for a in "$ROOT"/.claude/agents/*.md; do ln -sf "$a" ~/.claude/agents/; done
if [ ! -e ~/.claude/youtube ]; then ln -s "$ROOT/data" ~/.claude/youtube; fi
mkdir -p "$ROOT/data/cache/tts"
python3 -c "import PIL, numpy" 2>/dev/null || pip install -q pillow numpy
command -v ffmpeg >/dev/null || { echo "ffmpeg belum terpasang"; exit 1; }
command -v yt-dlp >/dev/null || pip install -q yt-dlp || true
echo "Redaksi siap: $(ls "$ROOT"/.claude/skills | wc -l) skill, $(ls "$ROOT"/.claude/agents | wc -l) agent."
