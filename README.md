# Disclaimer
I am in no way affiliated with CCP and running the launcher through linux is unsupported by them. Any issues should be reported here as tickets. Use at your own risk.  

# What is this?
Experimental Flatpak branch replacing EVE-O Preview with native Linux Naga Preview 0.14.2 (built from pinned upstream source). The existing controller and preview command are retained for compatibility.

The build uses the Freedesktop .NET 10 SDK extension and bundles it for runtime execution. Extension availability and build success are not yet verified. Naga runs natively, not inside the Wine prefix.

Build locally using the instructions below (do not use the main branch repository installer). Start EVE first, then Naga Preview. If logs are not detected automatically, select the logs folder under the Flatpak staging_prefix/drive_c/users directory in Naga's Performance tab. Test in Desktop Mode with X11/XWayland; Game Mode is unverified.

# Why use this over Steam?
This project offers a couple advantages over Steam. If these are not appealing to you, then using a Steam approach will likely make more sense for you.
1. Out-of-the-box Naga Preview configuration with automated updates. Native Linux preview, without Wine for the preview process
2. The ability to reopen the launcher if it closes without needing to kill all clients first
3. SSO Support to login via Steam/Epic

# Known Issues
1. Steam Game Mode requires the shortcut workaround described below.
2. Naga Preview is not supported when using the Game Mode workaround. Use Desktop Mode if you need Naga Preview.

# Installation 
### Installation
Use the local build instructions below.

You can also launch them from the cli:
```
flatpak run com.eveonline.EveOnline
flatpak run --command=eve-o-run com.eveonline.EveOnline
```

## Steam Game Mode (Steam Deck / Steam Machine)

If you add EVE Online to Steam as a non-Steam game from the desktop application menu, the generated shortcut uses the top-level `eve-wrapper` by default. This wrapper starts or forwards requests to a persistent D-Bus controller. The controller keeps the Flatpak sandbox alive even if the EVE launcher closes, allowing you to reopen the launcher without closing your running EVE clients. It also allows Naga Preview to share the same sandbox.

In Steam Game Mode, the default shortcut may cause Steam to return to the Play button immediately. To work around this, launch the internal EVE script directly instead of going through the controller.

1. In Desktop Mode, add EVE Online to Steam as a non-Steam game.
2. Open the shortcut's Properties in Steam.
3. Set the **Target** to `/usr/bin/flatpak` and the **Start In** directory to `/usr/bin`.
4. Set **Launch Options** to:

   ```bash
   run --command=eve-run-internal com.eveonline.EveOnline
   ```

   Alternatively, if the generated launch options already contain `--command=eve-wrapper`, replace it with `--command=eve-run-internal`.
5. Leave **Force the use of a specific Steam Play compatibility tool** disabled. The Flatpak already bundles Proton and UMU.
6. Close any existing EVE clients and Naga Preview before switching to Game Mode and launching the shortcut.

The equivalent terminal command is:

```bash
flatpak run --command=eve-run-internal com.eveonline.EveOnline
```

This workaround bypasses the controller and runs the internal launcher directly. The Game Mode configuration uses `PROTON_VERB=waitforexitandrun` when `STEAM_MULTIPLE_XWAYLANDS=1`, instead of the normal Desktop Mode `run` behavior. This workaround has been tested successfully on Steam Deck and is expected to work on Steam Machine as well.

**Limitations:** Naga Preview and reopening a closed launcher while clients are still running are not supported by this shortcut. SSO callbacks and multiple-client behavior have not been verified in Game Mode. Continue using the default desktop shortcut for the full controller-managed experience.

## Building and installing locally

For development or testing, you can build and install the Flatpak from source without the repository signing key. Run these commands from the root of a clone of this repository. The version and icon scripts require Python 3, curl, unzip, 7-Zip (`7z`), ImageMagick (`convert`), and icoutils (`wrestool`) on the host.

```bash
flatpak remote-add --if-not-exists --user flathub https://flathub.org/repo/flathub.flatpakrepo
flatpak install --user flathub org.flatpak.Builder

python3 ./scripts/versions.py
cd icons
bash ./extract_icons.sh
cd ..

flatpak run org.flatpak.Builder --user --force-clean --disable-rofiles-fuse \
  --install-deps-from=flathub --default-branch=stable --repo=out --install \
  build-dir com.eveonline.EveOnline.yml
```

The final command builds the application, installs its required runtimes and SDK extensions from Flathub, and installs the resulting Flatpak for your user. This is a local build rather than an installation from the project's automatically updated repository.

## Development dependencies on Steam Deck

ImageMagick (`convert`) and icoutils (`icotool` and `wrestool`) are used by the icon-generation tooling. They are not required to run the installed Flatpak.

### Distrobox (recommended)

From Konsole in Desktop Mode, create an Ubuntu container and install the tools without modifying SteamOS's read-only system filesystem:

```bash
distrobox create --name eve-dev --image docker.io/library/ubuntu:24.04
distrobox enter eve-dev
sudo apt update
sudo apt install -y imagemagick icoutils
mkdir -p ~/.local/bin
distrobox-export --bin /usr/bin/convert --export-path ~/.local/bin
distrobox-export --bin /usr/bin/icotool --export-path ~/.local/bin
distrobox-export --bin /usr/bin/wrestool --export-path ~/.local/bin
exit
```

Ensure the exported commands are on your host's `PATH` (add the export to `~/.bashrc` to persist it in Bash):

```bash
export PATH="$HOME/.local/bin:$PATH"
convert --version
icotool --version
wrestool --version
```

### Native SteamOS installation (alternative)

```bash
sudo steamos-readonly disable
sudo pacman -S imagemagick icoutils
sudo steamos-readonly enable
```

Packages installed directly on SteamOS may be removed by system updates; Distrobox avoids this issue.

## Troubleshooting and logs

The controller captures its lifecycle events, the EVE launcher/UMU output, and
Naga Preview stdout and stderr in rotating log files under
`~/.var/app/com.eveonline.EveOnline/data/logs/`. Each log is limited to 2 MiB
with three backups. Startup/forwarding errors are in `controller-startup.log`.

Watch the controller and preview logs during a relaunch:

```bash
tail -F ~/.var/app/com.eveonline.EveOnline/data/logs/{controller,eve-o-preview}.log
```

Collect the logs and basic version information into a compressed archive:

```bash
flatpak run --command=eve-collect-logs com.eveonline.EveOnline
```

The command prints the archive path (in the app's data directory). It includes
only the application logs and basic diagnostic metadata, not the Wine prefix or
game files. EVE login URIs and common token parameters are redacted on a
best-effort basis; review the archive for personal or authentication information
before posting it.

if you find this project useful, feel free to donate ISK to Mantis T Oboggan IGN.
