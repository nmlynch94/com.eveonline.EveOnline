#!/bin/bash
# EVE_MANGO_POC_WRAPPER
set -eu
original="$(dirname "$(realpath "$0")")/exefile.poc-original.exe"
root="${EVE_MANGO_POC_DIR:?Missing PoC session directory}"
config="$root/$$.conf"
umask 077
printf 'fps_limit=0\nfps_only\nshow_fps_limit\nposition=bottom-left\n' > "$config"
export MANGOHUD_CONFIGFILE="$config" MANGOHUD=1 DXVK_HUD=fps
unset MANGOHUD_CONFIG MANGOHUD_FPS_LIMIT DXVK_FRAME_RATE
# exec preserves the Linux PID if Wine does not spawn another loader.
# Use the existing runtime's Wine, not a nested UMU invocation.
exec "${EVE_MANGO_WINE:?Missing Wine loader}" "$original" "$@"
