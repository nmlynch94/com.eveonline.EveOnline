#!/bin/bash

set -euo pipefail

cd "$XDG_DATA_HOME"

. /app/constants.sh
if [[ ! -d "$WINEPREFIX/drive_c" || ! -d "$UMU_PROTON_DIR" ]]; then
  echo "EVE-O Preview requires an initialized EVE Online Wine prefix and Proton. Launch EVE Online first." >&2
  exit 1
fi

if [[ ! -x "$UMU_PROTON_DIR/files/bin/wine64" ]]; then
  echo "EVE-O Preview: bundled Proton wine64 executable not found." >&2
  exit 1
fi

cp /app/eve-o-preview.exe "$WINEPREFIX/eve-o-preview.exe"

# Running this using the full umu-run command causes eve-o to regularly hang
exec "$UMU_PROTON_DIR/files/bin/wine64" "$WINEPREFIX/eve-o-preview.exe"
