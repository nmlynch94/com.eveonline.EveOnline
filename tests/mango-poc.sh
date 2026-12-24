#!/bin/bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cc -O2 -Wall -Wextra -Werror -fPIC -shared \
  -o "$tmp/libeve-mango-poc.so" "$root/scripts/eve-mango-poc.c"
cat > "$tmp/probe.c" <<'EOF'
#include <stdio.h>
#include <stdlib.h>
int main(void)
{
    const char *path = getenv("MANGOHUD_CONFIGFILE");
    printf("%s\n", path ? path : "none");
    if (path && (!getenv("MANGOHUD") || !getenv("DXVK_HUD") ||
                 getenv("MANGOHUD_CONFIG") || getenv("DXVK_FRAME_RATE")))
        return 1;
    return 0;
}
EOF
cc -Wall -Wextra -Werror "$tmp/probe.c" -o "$tmp/exefile.exe"
cp "$tmp/exefile.exe" "$tmp/wine64"
cp "$tmp/exefile.exe" "$tmp/launcher.exe"
mkdir "$tmp/session"
probe() {
  env -u MANGOHUD_CONFIGFILE EVE_MANGO_POC=1 \
    EVE_MANGO_POC_DIR="$tmp/session" LD_PRELOAD="$tmp/libeve-mango-poc.so" \
    MANGOHUD_CONFIG=fps_limit=20 DXVK_FRAME_RATE=20 "$@"
}
[[ "$(probe "$tmp/launcher.exe" exefile.exe)" == none ]]
[[ "$(probe "$tmp/wine64" not-exefile.exe)" == none ]]
a="$(probe "$tmp/exefile.exe")"
b="$(probe "$tmp/wine64" 'C:\EVE\bin64\exefile.exe')"
[[ "$a" != "$b" && -f "$a" && -f "$b" ]]
grep -qx fps_limit=5 "$a"
grep -qx fps_limit=5 "$b"
[[ "$(stat -c '%a' "$a")" == 600 ]]
[[ "$(env -u MANGOHUD_CONFIGFILE EVE_MANGO_POC=0 \
  EVE_MANGO_POC_DIR="$tmp/session" LD_PRELOAD="$tmp/libeve-mango-poc.so" \
  "$tmp/exefile.exe")" == none ]]
[[ "$(find "$tmp/session" -name '*.conf' | wc -l)" -eq 2 ]]
printf '60 12\n' > "$tmp/policy.fps"
c="$(probe "$tmp/exefile.exe")"
grep -qx fps_limit=12 "$c"
echo "MangoHud constructor smoke test passed"
