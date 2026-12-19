#!/bin/bash
set -euo pipefail
cd "$XDG_DATA_HOME"
. /app/constants.sh
export DOTNET_BUNDLE_EXTRACT_BASE_DIR="$XDG_CACHE_HOME/naga-preview/dotnet"
mkdir -p "$DOTNET_BUNDLE_EXTRACT_BASE_DIR"
export GDK_BACKEND=x11
export DOTNET_ROOT=/app/lib/naga-dotnet
exec "$DOTNET_ROOT/bin/dotnet" /app/opt/naga-preview/NagaPreview.dll "$@"
