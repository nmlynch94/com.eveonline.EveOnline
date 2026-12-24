# Automatic per-client FPS policy (draft)

The opt-in 64-bit preload constructor identifies only the EVE client,
creates a private per-PID MangoHud config, and exports the config path using
normal libc setenv. It does not override libc or replace the game executable.

## Setup and launch

Close EVE clients and the existing D-Bus controller before installing a new
build or changing opt-in variables. Install the runtime-matching MangoHud
extension in the same Flatpak installation as the app:

```sh
flatpak install flathub org.freedesktop.Platform.VulkanLayer.MangoHud//26.08
flatpak run --env=EVE_MANGO_POC=1 com.eveonline.EveOnline
```

The launcher enables MangoHud and the DXVK HUD and stages the library in
writable app data so pressure-vessel can see it. If you tested the old
executable-wrapper build, the migration helper restores the original PE.

## FPS settings

```sh
flatpak run --command=eve-mango-poc com.eveonline.EveOnline
```

Enter foreground and background FPS in the form. Blank fields retain their
current values, and 0 means unlimited. Defaults are foreground 30 and
background 5. Settings are persisted under the app's XDG_DATA_HOME and
apply to running and future clients. A new client starts at the background
cap. The focused EVE client gets the foreground cap; all others (including
when another application has keyboard focus) get the background cap.

CLI equivalents and diagnostics:

```sh
flatpak run --command=eve-mango-poc com.eveonline.EveOnline --policy 45 10
flatpak run --command=eve-mango-poc com.eveonline.EveOnline --list
```

The old --set SESSION PID FPS command remains for debugging, but the
automatic policy reasserts its configured cap on the next poll.

## Implementation

The internal launcher stages the watcher script and starts it with
flatpak-spawn --host, using host python3 and libX11.so.6 (no new Flatpak
permissions; the app already permits host spawning). A lock prevents
duplicate watchers. A separate session lease keeps it alive while the
launcher is running; it also remains alive while a matching client exists.
It exits after 30 seconds with no launcher leases or live client.

The watcher resolves the host PID and the innermost namespace PID using
the client's initial EVE_MANGO_POC_DIR and /proc/PID/status NSpid. A client
is associated with a specific session and config, not just a PID.
It polls X11/XWayland input focus every 250 ms, walks up the focus window's
ancestors and reads _NET_WM_PID, checking the Wine WM_CLASS or EVE window
title. Both host and sandbox PID matches are accepted, but ambiguous
matches are never promoted. The watcher refreshes the process list once a
second and prunes orphan numeric config files older than 15 seconds only
after a successful scan. It preserves live config inodes and skips edits
when the requested cap already matches. Old session directories and staged
libraries are retained rather than risk breaking a still-launching Wine process.

The watcher uses the DISPLAY from the launch. Host X11 access needs a valid
host Xauthority, and host python3/libX11 are required. Missing display or
focus attribution falls back to background caps. Pure Wine Wayland windows
and multiple unrelated X servers are not supported by this first version;
verify XWayland behavior in Desktop and Steam Game Mode before merging.

## Test

Use DX11 with competing game/Gamescope FPS caps disabled. Launch two
clients. Verify the two rows in --list include their host and sandbox PIDs.
Choose distinctive foreground/background caps (e.g. 45/10). Switch between
clients, click the desktop, close one, then start another. Observe that
limits follow focus and the closed client's config disappears after the
grace period. Verify selected settings survive closing/relaunching EVE.
Inspect the controller launcher log or the terminal for watcher messages.

The native constructor test and mocked host PID/policy tests run with:

```sh
bash tests/mango-poc.sh
python3 tests/mango-policy.py
```

Those tests do not exercise a real X server, Flatpak build or game session.
The prior constructor and manual configuration reload worked on the user's
Fedora test, but automatic focus handling has not yet been verified in game.
Disable by closing clients/controller and relaunching without EVE_MANGO_POC.
This is not a claim of EULA compliance.


## Optional KSM experiment (independent of FPS limiting)

The same constructor can request kernel samepage merging for matching EVE
client processes via PR_SET_MEMORY_MERGE. Enable with EVE_KSM=1 independently
of EVE_MANGO_POC. This changes no global KSM settings or Flatpak permissions,
and does not hook libc. On an unsupported or blocked kernel, it logs the
error and continues launching normally. The kernel may propagate the
setting to client descendants. Other launch processes are not explicitly
opted in by the constructor.

Check the host's scanner state first:

```sh
cat /sys/kernel/mm/ksm/run
```

It must be 1 for scanning. If the setting is 0, an administrator may enable
the host scanner with sudo sh -c 'echo 1 > /sys/kernel/mm/ksm/run'. This is
a host-wide setting; the app never changes it. Do not force global
unmerging under memory pressure. Keep scanner tuning identical across both
runs. Close all EVE clients and the controller between runs.

Baseline (KSM opt-in disabled):

```sh
flatpak run --env=EVE_MANGO_POC=1 --env=EVE_KSM=0 com.eveonline.EveOnline
```

Test (opt-in enabled):

```sh
flatpak run --env=EVE_MANGO_POC=1 --env=EVE_KSM=1 com.eveonline.EveOnline
```

After launching three clients, verify on the host:

```sh
for pid in $(pgrep -x exefile.exe); do
    echo "=== PID $pid ==="
    cat /proc/$pid/ksm_stat
done
```

On supported kernels, ksm_merge_any should be yes with the opt-in. This
indicates registration, not actual sharing: watch merging_pages and
full_scans over time. Use identical undocked scenes, focus and 30/2 FPS
settings in each run. From the repository checkout on the host:

```sh
python3 scripts/eve-ksm-benchmark.py --duration 600 | tee ksm-off.csv
python3 scripts/eve-ksm-benchmark.py --duration 600 | tee ksm-on.csv
```

Keep focus on the same client while measuring. If the full_scans count
does not advance or sharing is still increasing, extend the run. The
benchmark logs client PSS, swap PSS, available system memory, client and
ksmd CPU, per-client KSM counters and global scanner counters. Global
pages_sharing and ksmd CPU include other registered processes; summed
process profit is a kernel estimate, not an independently measured physical
RAM saving. Missing counters are blank.

Test constructor behavior with bash tests/ksm-poc.sh (mocked kernel call
covers opt-in, nonclient, and failure behavior). Actual kernel behavior
must be verified on the host; this does not claim that KSM will reduce
EVE's working set. Disable the opt-in by closing clients/controller and
launching without EVE_KSM=1.
