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
1. Running in GameMode on a steam deck currently does not work. It works in Desktop Mode.
2. Even if you manage to launch it in GameMode, the window switcher does not detect launched clients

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
Now, you should have an icon in your application menu for both Eve-Online and Eve-O-Preview. Launch Eve Online first to initialize the Wine prefix and Proton. Both shortcuts use the same persistent Flatpak controller, so reopening either application routes the launch into the existing sandbox.

You can also launch them from the cli:
```
flatpak run com.eveonline.EveOnline
flatpak run --command=eve-o-run com.eveonline.EveOnline
```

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
