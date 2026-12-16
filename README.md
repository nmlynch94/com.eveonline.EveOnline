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
