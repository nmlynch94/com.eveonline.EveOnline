# Per-PID FPS experiment (not production-ready)

Build the branch using the repository's normal Flatpak build workflow. Install the matching MangoHud VulkanLayer extension for runtime 26.08 if available. The experiment is disabled by default.

Close all existing EVE clients and controller instances. Start the normal installed launcher with the opt-in environment (after initial launcher installation):
```sh
flatpak run --env=EVE_MANGO_POC=1 com.eveonline.EveOnline
```
If the controller strips the environment, test the internal launcher directly with `--command=eve-run-internal` instead. This bypasses controller behavior for diagnosis only.

Launch two DX11 EVE clients. Use DXVK HUD FPS and MangoHud's requested limit overlay as separate observations. Disable EVE's own restrictive frame cap and Gamescope's cap for the test; ensure baseline FPS exceeds the requested caps. DX12 uses VKD3D, not DXVK.

From another terminal:
```sh
flatpak run --command=eve-mango-poc com.eveonline.EveOnline --list
flatpak run --command=eve-mango-poc com.eveonline.EveOnline
flatpak run --command=eve-mango-poc com.eveonline.EveOnline --set SESSION PID 15
```
GUI uses Zenity in the sandbox if available, otherwise host Zenity through existing flatpak-spawn permission. CLI does not need Zenity. Use session and PID from --list. Entries include non-game processes and stale sessions; process labels are best effort and can be wrong across PID namespaces. Prefer the active session printed at launch. Do not treat a config entry as proof MangoHud loaded. 

Acceptance:
1. Check stderr for initializer PID/config lines and MangoHud load messages. Verify both clients display DXVK FPS and MangoHud cap.
2. Set client A to 10 FPS, B to 25. Confirm each independently, then swap values without restarting.
3. Set A to 0 (unlimited); B must stay capped. Repeat several edits to verify inotify reload.
4. Restart a client; identify its new PID/config. Repeat in Desktop and Game Mode separately.
5. With PoC disabled, verify normal launch behavior.

Known blockers: LD_PRELOAD may be filtered by UMU/pressure-vessel or not reach Wine child processes. The extension's layer manifest/library must be visible inside the nested runtime. The shim is 64-bit and may generate harmless wrong-ELF warnings for 32-bit processes. Config filenames use the PID as seen by the constructor, not necessarily the host PID. The UI edits config files, not process memory; a successful write is not evidence the game applied it. No focus automation, no game executable replacement, no new host permissions. The URI/install launcher paths are not instrumented in this first experiment. No runtime validation has been performed. If preload propagation fails, investigate Wine loader interception or a purpose-built MangoHud patch instead of claiming the PoC works.
