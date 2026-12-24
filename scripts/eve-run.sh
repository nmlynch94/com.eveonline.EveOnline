#!/bin/bash
set -e

uri="$1"
EVE_ONLINE_LAUNCHER_URL="https://launcher.ccpgames.com/eve-online/release/win32/x64/eve-online-1.9.4-full.nupkg"
EVE_ONLINE_LAUNCHER_NAME="eve-online-1.9.4-full.nupkg"
EVE_ONLINE_LAUNCHER_SHA512="70cd86437d7de0566228b7a5b0a5abd2c6c83bd3c6cb7e8f09678dec75c2f3ed2ca3b323227947c81c127ac41a0b27a052157baec1f4feecca6885518c9417a0"

. /app/constants.sh

# This is an unfortunate hack needed because the /app dir is not mounted inside the steam runtime. The paths seen by umu-run is different than is seen by scripts in the steam runtime. Let me know if you have ideas on how to avoid this.
if [[ -f "$UMU_PROTON_DIR/proton" ]]; then
  LOCAL_SHA256="$(sha256sum $UMU_PROTON_DIR/proton | awk '{ print $1 }')"
  FLATPAK_SHA256="$(sha256sum /app/opt/proton/proton | awk '{ print $1 }')"

  if [[ "$LOCAL_SHA256" != "$FLATPAK_SHA256" ]]; then
    echo "$LOCAL_SHA256 does not match $FLATPAK_SHA256. Updating proton ge..."

    rm -rf "$UMU_PROTON_DIR"
    mkdir -p "$UMU_PROTON_DIR"
    cp -r /app/opt/proton/* "$UMU_PROTON_DIR/"
  else
    echo "$LOCAL_SHA256 DOES match $FLATPAK_SHA256. No proton ge update needed."
  fi

else
  mkdir -p "$UMU_PROTON_DIR"
  cp -r /app/opt/proton/* "$UMU_PROTON_DIR/"
fi

# Restore any executable substitution left by the earlier PoC. Never install a
# replacement executable in this version.
poc_root="$XDG_DATA_HOME/eve-mango-poc"
if [[ -f "$poc_root/target" || -n "${EVE_MANGO_EXEFILE:-}" ]]; then
  EVE_MANGO_EXEFILE="${EVE_MANGO_EXEFILE:-$(cat "$poc_root/target")}" /app/bin/eve-mango-prepare
  rm -f "$poc_root/target"
fi
export EVE_MANGO_POC="${EVE_MANGO_POC:-1}"
# If the matching Vulkan layer is unavailable, launch normally instead.
if [[ "$EVE_MANGO_POC" == 1 ]] &&
   ! compgen -G "/app/lib/extensions/vulkan/MangoHud/share/vulkan/implicit_layer.d/*.json" >/dev/null &&
   ! compgen -G "/usr/lib/extensions/vulkan/MangoHud/share/vulkan/implicit_layer.d/*.json" >/dev/null; then
  echo "[eve-mango-poc] MangoHud extension is missing; starting without the FPS limiter" >&2
  export EVE_MANGO_POC=0
fi
if [[ "$EVE_MANGO_POC" == 1 ]]; then
  mkdir -p "$poc_root"
  export EVE_MANGO_POC_DIR="$(mktemp -d "$poc_root/session-XXXXXXXX")"
  # /app is not visible inside the nested Steam runtime. Stage the library
  # alongside the session configs in writable app data before starting UMU.
  install -m644 /app/lib/libeve-mango-poc.so "$EVE_MANGO_POC_DIR/libeve-mango-poc.so"
  # Mark this session live even before any client is launched.
  exec {poc_lease_fd}>"$EVE_MANGO_POC_DIR/launcher.lock"
  flock -x "$poc_lease_fd"
  # The watcher runs on the host to resolve PIDs in all Flatpak namespaces.
  # A single root-level lock prevents duplicate watchers on subsequent launches.
  install -m644 /app/bin/eve-mango-poc "$EVE_MANGO_POC_DIR/fps-watch.py"
  (
    exec {poc_lease_fd}>&-
    flatpak-spawn --host --env="DISPLAY=${DISPLAY:-}" python3 \
      "$EVE_MANGO_POC_DIR/fps-watch.py" --watch "$poc_root"
  ) &
  # Do not start clients at 1 FPS if the host watcher could not be launched.
  watcher_ready=0
  for attempt in {1..30}; do
    if [[ -f "$poc_root/watcher.lock" ]] && ! flock -n "$poc_root/watcher.lock" true; then
      watcher_ready=1
      break
    fi
    sleep 0.1
  done
  if [[ "$watcher_ready" == 1 ]]; then
    # Activation needs to be inherited before Proton initializes its Vulkan layer.
    export MANGOHUD=1 DXVK_HUD=fps
    export XDG_DATA_DIRS="/app/lib/extensions/vulkan/MangoHud/share:/usr/lib/extensions/vulkan/MangoHud/share:$XDG_DATA_DIRS"
    export LD_PRELOAD="$EVE_MANGO_POC_DIR/libeve-mango-poc.so${LD_PRELOAD:+:$LD_PRELOAD}"
    echo "[eve-mango-poc] session=$EVE_MANGO_POC_DIR (FPS limiter enabled)"
  else
    echo "[eve-mango-poc] host watcher unavailable; starting without the FPS limiter" >&2
    export EVE_MANGO_POC=0
    exec {poc_lease_fd}>&-
  fi
fi

cd "$XDG_DATA_HOME"

eve_online_setup_exe_url="https://launcher.ccpgames.com/eve-online/release/win32/x64/eve-online-latest+Setup.exe"
eve_online_installer_name="eve-online-setup.exe"

eve_launcher_exe_path="$WINEPREFIX/drive_c/users/steamuser/AppData/Local/eve-online/eve-online.exe"

# Install if the eve-online exe does not exist
if ! [ -f "$eve_launcher_exe_path" ]; then
  # Install dotnet8 and launch
  umu-run winetricks -q dotnet8
  curl -o "$eve_online_installer_name" -L "$eve_online_setup_exe_url"
  WINE_NO_PRIV_ELEVATION=1 umu-run "$eve_online_installer_name"
  rm "$eve_online_installer_name"
fi

if [[ "${uri}" =~ ^eveonline:// ]]; then
  echo "Launching EVE Online from URI"
  umu-run "$WINEPREFIX/drive_c/users/$USER/AppData/Local/eve-online/app-1.9.4/eve-online.exe" "$uri"
  exit 0
fi

# Workaround for bug in 1.10.0 launcher. See latest: https://github.com/ValveSoftware/Proton/issues/1223
if ! [ -d "$WINEPREFIX/drive_c/users/$USER/AppData/Local/eve-online/app-1.9.4" ]; then
  EVE_ONLINE_LAUNCHER_URL="https://launcher.ccpgames.com/eve-online/release/win32/x64/eve-online-1.9.4-full.nupkg"
  EVE_ONLINE_LAUNCHER_NAME="eve-online-1.9.4-full.nupkg"
  EVE_ONLINE_LAUNCHER_SHA512="70cd86437d7de0566228b7a5b0a5abd2c6c83bd3c6cb7e8f09678dec75c2f3ed2ca3b323227947c81c127ac41a0b27a052157baec1f4feecca6885518c9417a0"

  wget "$EVE_ONLINE_LAUNCHER_URL" -O "$EVE_ONLINE_LAUNCHER_NAME"

  # Check SHA512 against downloaded file
  echo "$EVE_ONLINE_LAUNCHER_SHA512  $EVE_ONLINE_LAUNCHER_NAME" | sha512sum -c -
  unzip "$EVE_ONLINE_LAUNCHER_NAME" -d out/
  mv out/lib/net45 "$WINEPREFIX/drive_c/users/$USER/AppData/Local/eve-online/app-1.9.4"

  # Cleanup
  rm -rf out/
  umu-run "$WINEPREFIX/drive_c/users/$USER/AppData/Local/eve-online/app-1.9.4/eve-online.exe"
  exit 0
fi

echo "Game installation detected. Running now..."
umu-run "$WINEPREFIX/drive_c/users/$USER/AppData/Local/eve-online/app-1.9.4/eve-online.exe"
