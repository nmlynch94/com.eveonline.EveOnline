#!/bin/bash

set -euo pipefail

cd "$XDG_DATA_HOME"

. /app/constants.sh
if [[ ! -d "$WINEPREFIX/drive_c" || ! -d "$UMU_PROTON_DIR" ]]; then
  echo "EVE-O Preview requires an initialized EVE Online Wine prefix and Proton. Launch EVE Online first." >&2
  exit 1
fi

# Proton 11 uses a unified Wine loader; older Proton versions have wine64.
wine="$UMU_PROTON_DIR/files/bin/wine64"
if [[ ! -x "$wine" ]]; then
  wine="$UMU_PROTON_DIR/files/bin/wine"
fi
if [[ ! -x "$wine" ]]; then
  echo "EVE-O Preview: bundled Proton wine/wine64 executable not found." >&2
  exit 1
fi

cp /app/eve-o-preview.exe "$WINEPREFIX/eve-o-preview.exe"

# Running this using the full umu-run command causes eve-o to regularly hang
printf 'EVE-O Preview: starting with Proton loader %s\n' "${wine##*/}"
exec "$wine" "$WINEPREFIX/eve-o-preview.exe"
