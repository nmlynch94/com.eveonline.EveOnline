# Per-client FPS experiment (draft)

No custom native library or LD_PRELOAD. Based on the Jagex Flatpak's RuneLite.exe shell script precedent. The Flatpak packages a shell wrapper at build time; eve-run-internal installs it at runtime before starting the launcher, preserving the original PE next to it.

Close all EVE clients and controller instances before enabling or disabling. Locate the installed client from inside the Flatpak:
```sh
flatpak run --command=sh com.eveonline.EveOnline -c 'find "$WINEPREFIX" "$XDG_DATA_HOME" "$HOME/Games" -iname exefile.exe 2>/dev/null'
```
Choose the actual client path (not a cache or installer). Launch:
```sh
flatpak run --env=EVE_MANGO_POC=1 --env=EVE_MANGO_EXEFILE=/actual/path/exefile.exe com.eveonline.EveOnline
```
Install the matching MangoHud extension if available. If the controller was already running it may not inherit the opt-in environment; stop it first. The internal launcher also supports this experiment.

The wrapper creates a unique config named after its shell PID, exports MANGOHUD_CONFIGFILE, MANGOHUD=1 and DXVK_HUD=fps, then execs the existing Proton Wine loader with the original executable and arguments. No nested UMU launch. PID is a launch identifier until verified against the actual Wine client PID.

```sh
flatpak run --command=eve-mango-poc com.eveonline.EveOnline --list
flatpak run --command=eve-mango-poc com.eveonline.EveOnline
flatpak run --command=eve-mango-poc com.eveonline.EveOnline --set SESSION PID 15
```
Zenity UI or CLI. Config entries may be stale; labels are best effort across PID namespaces. Verify using DX11 and DXVK HUD. Set two clients to 10 and 25 FPS, swap limits, then set one to 0. Disable competing game/Gamescope caps. Repeat in Desktop and Game Mode.

Rollback: close all clients/controller and run normally without EVE_MANGO_POC. The stored target path is used to restore the original if the wrapper marker is present. If a launcher update overwrites the wrapper while a backup exists, inspect both files manually; the helper refuses to overwrite the backup. Do not run launcher repair or update while experimenting. 

Unverified: Wine may not execute a shell script for EVE's particular launch API, launcher integrity checks may reject substitution, the nested runtime may see different paths for the config directory or Wine loader, and Wine may spawn a different PID or lose the environment. The original PE filename changes, which may affect game behavior. This is not a claim of EULA compliance. No Flatpak build or game runtime test has been performed. Explicit path selection is intentional for this first test, rather than guessing an installation location.
