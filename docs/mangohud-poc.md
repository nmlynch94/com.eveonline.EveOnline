# Per-client FPS experiment (draft)

This version replaces executable substitution with an opt-in native 64-bit
library, libeve-mango-poc.so. It exports no libc interposition symbols. Its
constructor checks the command line (only argv[0], or argv[1] when argv[0] is
a Wine loader) for the exact exefile.exe basename, including Windows paths.
Other processes are untouched. It uses normal setenv/unsetenv and getpid(),
writes a mode-0600 config inside a private launch session directory, and logs
the assigned path. It does not change the PE or hook setenv/execve.

## Launch

Close all clients and the existing D-Bus controller before changing the
opt-in environment. Install the matching MangoHud extension if necessary.
Build/install this branch as usual, then launch:

```sh
flatpak run --env=EVE_MANGO_POC=1 com.eveonline.EveOnline
```

No EVE_MANGO_EXEFILE is required. If you tested the old shell-wrapper build,
the stored target path is used to restore the original PE before launch.
If the launcher updated the target and left a backup, inspect that manually.

The internal launcher stages the native library in the private session
directory under XDG_DATA_HOME, because /app is not visible inside the nested
Steam runtime. It prepends it to any existing LD_PRELOAD. The constructor
sets MANGOHUD_CONFIGFILE, MANGOHUD=1 and DXVK_HUD=fps for matching clients
only, and removes fixed environment FPS/config overrides. Default config
has fps_limit=0 (unlimited).

## Test

```sh
flatpak run --command=eve-mango-poc com.eveonline.EveOnline --list
flatpak run --command=eve-mango-poc com.eveonline.EveOnline
flatpak run --command=eve-mango-poc com.eveonline.EveOnline --set SESSION PID 15
```

Use DX11 and disable competing game/Gamescope FPS caps. Start two clients and
confirm two distinct config files and the MangoHud/DXVK FPS overlays. Set the
first to 10 and the second to 25, swap the limits, then set one to 0.
Observe whether they change automatically without restart. If not, try
MangoHud's manual reload shortcut (Left Shift+F4) in the affected client.
The UI writes in place rather than replacing the watched inode.

Check the controller launcher log for [eve-mango-poc] pid=... config=...
(or terminal output when using the internal launcher directly). If no
client config appears, check for loader warnings, whether pressure-vessel
preserves LD_PRELOAD and the session path, and Wine's initial argv layout.
If you can see the client PID, /proc/PID/maps can confirm the library is
mapped. Do not use /proc/PID/environ as proof of constructor setenv: Linux
normally exposes the initial environment block, not later libc changes.
Session PIDs are namespace-local; UI process labels are best effort.

Disable by closing clients/controller and relaunching without EVE_MANGO_POC.
Old session files are retained for diagnostics.

## Limitations

This is a 64-bit PoC; a 32-bit loader may ignore the library with a wrong ELF
class warning. Wine may initialize with a different argv layout, or the
nested runtime may strip/remap the preload/config path. Constructor timing
relative to Vulkan initialization and automatic FPS reload are unverified in
the actual game. If the constructor runs too early to identify the client,
do not silently broaden it to match unrelated Wine processes. No Flatpak or
EVE runtime verification has been performed, and this is not a claim of EULA
compliance.
