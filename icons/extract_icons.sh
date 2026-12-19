#!/bin/bash
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
dest="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/256"
mkdir -p "$dest"
cd "$tmp"
curl -fL "https://launcher.ccpgames.com/eve-online/release/win32/x64/eve-online-latest+Setup.exe" -o Eve-Launcher.exe
7z x Eve-Launcher.exe
convert setupIcon.ico eve-icon.png
cp eve-icon-18.png "$dest/eve-256.png"
