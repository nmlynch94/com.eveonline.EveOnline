#!/usr/bin/env python3
"""Foreground/background FPS policy. Host watcher resolves Flatpak PID namespaces."""
import argparse
import ctypes as C
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

DEFAULT = (30, 1)
GRACE = 15
POLL = 0.25
ROOT = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "eve-mango-poc"


def valid_fps(value):
    value = int(value)
    if not 0 <= value <= 240:
        raise ValueError("FPS must be 0–240 (0 = unlimited)")
    return value


def policy(root):
    try:
        fg, bg = (valid_fps(v) for v in (root / "policy.fps").read_text().split())
        return fg, bg
    except (OSError, ValueError):
        return DEFAULT


def atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def set_policy(root, fg, bg):
    fg, bg = valid_fps(fg), valid_fps(bg)
    atomic_write(root / "policy.fps", f"{fg} {bg}\n")


def set_limit(path, fps):
    fps = valid_fps(fps)
    # Preserve the inode watched by MangoHud; never touch an unchanged file.
    with path.open("r+", encoding="utf-8") as f:
        lines = f.read().splitlines()
        if lines.count(f"fps_limit={fps}") == 1 and sum(
            line.startswith("fps_limit=") for line in lines
        ) == 1:
            return
        lines = [line for line in lines if not line.startswith("fps_limit=")]
        f.seek(0)
        f.write(f"fps_limit={fps}\n" + "\n".join(lines) + "\n")
        f.truncate()


def discover(root, proc=Path("/proc")):
    """Return config -> (host PID, innermost PID), and whether cleanup is safe."""
    live = {}
    complete = True
    for p in proc.iterdir():
        if not p.name.isdecimal():
            continue
        try:
            if (p / "comm").read_text().strip().lower() != "exefile.exe":
                continue
            env = dict(item.split(b"=", 1) for item in
                       (p / "environ").read_bytes().split(b"\0") if b"=" in item)
            raw = env.get(b"EVE_MANGO_POC_DIR")
            if not raw:
                continue
            session = Path(os.fsdecode(raw)).resolve()
            if session.parent != root or not session.name.startswith("session-"):
                continue
            status = (p / "status").read_text()
            ids = next(line.split()[1:] for line in status.splitlines()
                       if line.startswith("NSpid:"))
            pid = int(ids[-1])
            config = session / f"{pid}.conf"
            if config.is_file():
                live[config] = (int(p.name), pid)
        except (FileNotFoundError, ProcessLookupError):
            continue  # process exited during the scan
        except (OSError, ValueError, StopIteration):
            # Never delete files on a partial/permission-denied client scan.
            complete = False
    return live, complete


def prune(root, live, complete, now=None):
    if not complete:
        return
    now = time.time() if now is None else now
    for p in root.glob("session-*/*.conf"):
        if p in live or not p.stem.isdecimal():
            continue
        try:
            if now - p.stat().st_mtime >= GRACE:
                p.unlink()
        except FileNotFoundError:
            pass


def has_lease(root):
    for p in root.glob("session-*/launcher.lock"):
        try:
            with p.open("rb") as f:
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    return True
        except OSError:
            continue
    return False


class XFocus:
    """Read-only X11/XWayland focus; no synthetic input or window manipulation."""

    def __init__(self):
        self.x = C.CDLL("libX11.so.6")
        self.bind("XOpenDisplay", C.c_void_p, C.c_char_p)
        self.bind("XCloseDisplay", C.c_int, C.c_void_p)
        self.bind("XDefaultRootWindow", C.c_ulong, C.c_void_p)
        self.bind("XInternAtom", C.c_ulong, C.c_void_p, C.c_char_p, C.c_int)
        self.bind("XGetInputFocus", C.c_int, C.c_void_p, C.POINTER(C.c_ulong), C.POINTER(C.c_int))
        self.bind("XQueryTree", C.c_int, C.c_void_p, C.c_ulong,
                  C.POINTER(C.c_ulong), C.POINTER(C.c_ulong),
                  C.POINTER(C.c_void_p), C.POINTER(C.c_uint))
        self.bind("XGetWindowProperty", C.c_int, C.c_void_p, C.c_ulong, C.c_ulong,
                  C.c_long, C.c_long, C.c_int, C.c_ulong, C.POINTER(C.c_ulong),
                  C.POINTER(C.c_int), C.POINTER(C.c_ulong), C.POINTER(C.c_ulong),
                  C.POINTER(C.c_void_p))
        self.bind("XFree", C.c_int, C.c_void_p)
        # A window can disappear between querying focus and reading its PID.
        callback = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p)
        self.error_handler = callback(lambda *_: 0)
        self.bind("XSetErrorHandler", C.c_void_p, callback)
        self.x.XSetErrorHandler(self.error_handler)
        self.display = self.x.XOpenDisplay(None)
        if not self.display:
            raise OSError("cannot open X11 display")
        self.root = self.x.XDefaultRootWindow(self.display)
        self.atoms = {name: self.x.XInternAtom(self.display, name.encode(), 0)
                      for name in ("_NET_WM_PID", "WM_CLASS",
                                   "_NET_WM_NAME", "WM_NAME")}

    def bind(self, name, result, *args):
        fn = getattr(self.x, name)
        fn.restype = result
        fn.argtypes = args

    def prop(self, window, name):
        kind, count, remain = C.c_ulong(), C.c_ulong(), C.c_ulong()
        fmt, data = C.c_int(), C.c_void_p()
        rc = self.x.XGetWindowProperty(self.display, window, self.atoms[name],
                                      0, 256, 0, 0, C.byref(kind), C.byref(fmt),
                                      C.byref(count), C.byref(remain), C.byref(data))
        try:
            if rc or not data or not count.value:
                return None
            if fmt.value == 32:
                return C.cast(data, C.POINTER(C.c_ulong))[0]
            if fmt.value == 8:
                return C.string_at(data, count.value)
            return None
        finally:
            if data:
                self.x.XFree(data)

    def parent(self, window):
        root, parent = C.c_ulong(), C.c_ulong()
        children, count = C.c_void_p(), C.c_uint()
        ok = self.x.XQueryTree(self.display, window, C.byref(root), C.byref(parent),
                               C.byref(children), C.byref(count))
        if children:
            self.x.XFree(children)
        return parent.value if ok else 0

    def client_pid(self, window):
        for _ in range(16):
            if window in (0, 1, self.root):
                break
            pid = self.prop(window, "_NET_WM_PID")
            cls = self.prop(window, "WM_CLASS") or b""
            title = self.prop(window, "_NET_WM_NAME") or self.prop(window, "WM_NAME") or b""
            if isinstance(pid, int) and (
                isinstance(cls, bytes) and b"exefile.exe" in cls.lower() or
                isinstance(title, bytes) and (title == b"EVE" or title.startswith(b"EVE -"))
            ):
                return pid
            window = self.parent(window)
        return None

    def focused(self):
        win, revert = C.c_ulong(), C.c_int()
        self.x.XGetInputFocus(self.display, C.byref(win), C.byref(revert))
        if win.value in (0, 1, self.root):
            return None
        # Follow child focus to Wine's top-level window. Avoid a stale
        # _NET_ACTIVE_WINDOW when XWayland has lost keyboard focus.
        return self.client_pid(win.value)


def selected_config(live, focus):
    if focus is None:
        return None
    matches = [p for p, ids in live.items() if focus in ids]
    return matches[0] if len(matches) == 1 else None


def client_caps(live, focus_pid, focus_available, fg, bg):
    focused = selected_config(live, focus_pid)
    # Missing X server or ambiguous namespace PID must not freeze every
    # client at the 1 FPS background default.
    fallback = not focus_available or (focus_pid is not None and focused is None)
    return focused, {p: fg if p == focused or fallback else bg for p in live}


def watch(root):
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    with (root / "watcher.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        print("[eve-mango-poc] automatic FPS watcher started", flush=True)
        x = None
        live = {}
        state = None
        next_scan = next_connect = 0
        idle_since = time.monotonic()
        complete = False
        while True:
            now = time.monotonic()
            if now >= next_scan:
                live, complete = discover(root)
                prune(root, live, complete)
                next_scan = now + 1
                if live or has_lease(root):
                    idle_since = now
                elif now - idle_since >= 30:
                    break
            if x is None and now >= next_connect:
                try:
                    x = XFocus()
                except OSError as e:
                    print(f"[eve-mango-poc] {e}; using foreground FPS until focus tracking is available", flush=True)
                    next_connect = now + 15
            focus_pid = x.focused() if x else None
            fg, bg = policy(root)
            focused, caps = client_caps(live, focus_pid, x is not None, fg, bg)
            rows = []
            # Do not promote a new window until the old foreground is demoted.
            for p, (host_pid, pid) in sorted(live.items(), key=lambda item: item[0] == focused):
                limit = caps[p]
                try:
                    set_limit(p, limit)
                except OSError:
                    continue
                rows.append(dict(session=p.parent.name, pid=pid, host_pid=host_pid,
                                 fps=limit, focused=p == focused))
            new_state = json.dumps(rows, sort_keys=True)
            if new_state != state:
                atomic_write(root / "active.json", new_state)
                state = new_state
            time.sleep(POLL)
        atomic_write(root / "active.json", "[]")
        print("[eve-mango-poc] automatic FPS watcher stopped", flush=True)


def active(root):
    try:
        with (root / "watcher.lock").open("rb") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return json.loads((root / "active.json").read_text())
    except (OSError, ValueError):
        pass
    return []


def ui(root):
    fg, bg = policy(root)
    zen = ["zenity"] if shutil.which("zenity") else ["flatpak-spawn", "--host", "zenity"]
    result = subprocess.run(zen + ["--forms", "--title=EVE FPS settings",
        "--text=0 = unlimited. Leave a field blank to keep its current value.",
        "--add-entry=Foreground FPS (current: %d)" % fg,
        "--add-entry=Background FPS (current: %d)" % bg, "--separator=|"],
        capture_output=True, text=True)
    if result.returncode:
        if result.stderr:
            print(result.stderr)
        return
    try:
        a, b = result.stdout.strip().split("|")
        set_policy(root, a or fg, b or bg)
    except ValueError as e:
        subprocess.run(zen + ["--error", "--text=" + str(e)])
        return
    print(f"Saved foreground/background FPS: {policy(root)}")


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--list", action="store_true")
    group.add_argument("--set", nargs=3, metavar=("SESSION", "PID", "FPS"))
    group.add_argument("--policy", nargs=2, metavar=("FOREGROUND", "BACKGROUND"))
    group.add_argument("--watch", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.watch:
        watch(args.watch)
    elif args.list:
        for row in active(ROOT):
            print(row["session"], row["pid"], "host PID", row["host_pid"],
                  "focused" if row["focused"] else "background", "fps_limit=" + str(row["fps"]))
    elif args.policy:
        set_policy(ROOT, *args.policy)
    elif args.set:
        session, pid, fps = args.set
        if not any(r["session"] == session and str(r["pid"]) == pid for r in active(ROOT)):
            parser.error("Unknown active session/PID; use --list")
        set_limit(ROOT / session / (pid + ".conf"), fps)
        print("Temporary manual cap; the automatic policy will reassert itself.")
    else:
        ui(ROOT)


if __name__ == "__main__":
    main()
