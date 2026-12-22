#!/usr/bin/env python3
"""Manual FPS control for the experimental MangoHud session."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(os.environ["XDG_DATA_HOME"]) / "eve-mango-poc"

def configs():
    return sorted(root.glob("session-*/*.conf"), key=lambda p: p.stat().st_mtime, reverse=True)

def label(p):
    try:
        return Path("/proc", p.stem, "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")[:180]
    except OSError:
        return "PID not visible in this namespace"

def set_limit(p, fps):
    if not 0 <= fps <= 240:
        raise ValueError("FPS must be 0–240 (0 = unlimited)")
    # Keep the watched inode; MangoHud reloads on IN_MODIFY.
    with p.open("r+", encoding="utf-8") as f:
        lines = f.read().splitlines()
        lines = [line for line in lines if not line.startswith("fps_limit=")]
        f.seek(0)
        f.write("fps_limit=" + str(fps) + "\n" + "\n".join(lines) + "\n")
        f.truncate()
    print(f"Requested {fps} FPS for {p}; verify with DXVK HUD.")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--set", nargs=3, metavar=("SESSION", "PID", "FPS"))
    args = parser.parse_args()
    paths = configs()
    if args.list:
        for p in paths:
            print(p.parent.name, p.stem, label(p), p.read_text().splitlines()[0])
        return
    if args.set:
        session, pid, fps = args.set
        p = next((p for p in paths if p.parent.name == session and p.stem == pid), None)
        if p is None:
            parser.error("Unknown session/PID; use --list")
        set_limit(p, int(fps))
        return
    zen = ["zenity"] if shutil.which("zenity") else ["flatpak-spawn", "--host", "zenity"]
    if not paths:
        parser.error("No configs found; launch EVE with the PoC enabled")
    rows = []
    for p in paths:
        rows.extend([str(p), p.parent.name, p.stem, label(p), p.read_text().splitlines()[0]])
    result = subprocess.run(zen + ["--list", "--title=EVE FPS PoC", "--width=900", "--height=500",
        "--column=Path", "--hide-column=1", "--print-column=1", "--column=Session",
        "--column=PID", "--column=Process (best effort)", "--column=Requested cap"] + rows,
        capture_output=True, text=True)
    if result.returncode:
        if result.stderr:
            print(result.stderr)
        return
    p = next((p for p in paths if str(p) == result.stdout.strip()), None)
    if p is None:
        return
    result = subprocess.run(zen + ["--entry", "--title=Set FPS", "--text=0 = unlimited; 1–240 FPS", "--entry-text=15"], capture_output=True, text=True)
    if result.returncode == 0:
        set_limit(p, int(result.stdout.strip()))

if __name__ == "__main__":
    main()
