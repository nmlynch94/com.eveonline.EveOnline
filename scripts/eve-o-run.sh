#!/bin/bash
set -euo pipefail
cd "$XDG_DATA_HOME"
. /app/constants.sh
export DOTNET_BUNDLE_EXTRACT_BASE_DIR="$XDG_CACHE_HOME/naga-preview/dotnet"
mkdir -p "$DOTNET_BUNDLE_EXTRACT_BASE_DIR"
export GDK_BACKEND=x11
exec /app/opt/naga-preview/NagaPreview "$@"
