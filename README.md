# Disclaimer
I am in no way affiliated with CCP and running the launcher through linux is unsupported by them. Any issues should be reported here as tickets. Use at your own risk.  

# What is this?
EVE Online launcher packaged in a flatpak, configured to work with EVE-O Preview out of the box. Eve-O needs to run in the same prefix as eve, and by default proton doesn't allow two processes to run in the same prefix. This simplifies the setup to work around these issues.

# Why use this over Steam?
This project offers a couple advantages over Steam. If these are not appealing to you, then using a Steam approach will likely make more sense for you.
1. Out-of-the-box EVE-O-Preview configuration with automated updates. No need to use protontricks or rig up a wine command with steam's WinePrefix
2. The ability to reopen the launcher if it closes without needing to kill all clients first
3. SSO Support to login via Steam/Epic

# Known Issues
1. Steam Game Mode requires the shortcut workaround described below.
2. EVE-O Preview is not supported when using the Game Mode workaround. Use Desktop Mode if you need EVE-O Preview.

# Installation 
### Dependencies
- wmctrl - This is used by eve-o to switch the focus of the windows on the host. Usually just wmctrl in the package manager.
- If on an immutable distro like bazzite, you can install via `rpm-ostree install wmctrl`

### Repo (automated updates) - This below command is the only one you need to run to get the launcher running.
- Open a terminal (konsole, etc)
- Run 
```
curl -fSsL https://raw.githubusercontent.com/nmlynch94/com.eveonline.EveOnline/refs/heads/main/install-eve-online-repo.sh | bash
```
The installer also installs the matching MangoHud Vulkan extension from Flathub in the same user installation, so automatic foreground/background FPS limiting works without an additional installation command.

Your application menu should now contain EVE Online, EVE O Preview, and EVE FPS Settings. Launch EVE Online first to initialize the Wine prefix and Proton. The game and preview shortcuts use the same persistent Flatpak controller. EVE FPS Settings opens the foreground/background FPS configuration directly, whether or not the game is running. Changes apply to running clients and are saved for future launches.

You can also launch them from the cli:
```
flatpak run com.eveonline.EveOnline
flatpak run --command=eve-o-run com.eveonline.EveOnline
flatpak run --command=eve-mango-poc com.eveonline.EveOnline
```

## Steam Game Mode (Steam Deck / Steam Machine)

If you add EVE Online to Steam as a non-Steam game from the desktop application menu, the generated shortcut uses the top-level `eve-wrapper` by default. This wrapper starts or forwards requests to a persistent D-Bus controller. The controller keeps the Flatpak sandbox alive even if the EVE launcher closes, allowing you to reopen the launcher without closing your running EVE clients. It also allows EVE-O Preview to share the same sandbox.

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
6. Close any existing EVE clients and EVE-O Preview before switching to Game Mode and launching the shortcut.

The equivalent terminal command is:

```bash
flatpak run --command=eve-run-internal com.eveonline.EveOnline
```

This workaround bypasses the controller and runs the internal launcher directly. The Game Mode configuration uses `PROTON_VERB=waitforexitandrun` when `STEAM_MULTIPLE_XWAYLANDS=1`, instead of the normal Desktop Mode `run` behavior. This workaround has been tested successfully on Steam Deck and is expected to work on Steam Machine as well.

**Limitations:** EVE-O Preview and reopening a closed launcher while clients are still running are not supported by this shortcut. SSO callbacks and multiple-client behavior have not been verified in Game Mode. Continue using the default desktop shortcut for the full controller-managed experience.

## Building and installing locally

For development or testing, you can build and install the Flatpak from source without the repository signing key. Run these commands from the root of a clone of this repository. The version and icon scripts require Python 3, curl, unzip, 7-Zip (`7z`), ImageMagick (`convert`), and icoutils (`wrestool`) on the host.

```bash
flatpak remote-add --if-not-exists --user flathub https://flathub.org/repo/flathub.flatpakrepo
flatpak install --user flathub org.flatpak.Builder \
  org.freedesktop.Platform.VulkanLayer.MangoHud//26.08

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
EVE-O Preview stdout and stderr in rotating log files under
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
