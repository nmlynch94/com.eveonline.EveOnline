#!/bin/bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
# Mock only the kernel call in this test library; production has no wrapper.
cat > "$tmp/mock.c" <<'EOF'
#include <errno.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
int __wrap_prctl(int option, ...)
{
    va_list args;
    va_start(args, option);
    unsigned long value = va_arg(args, unsigned long);
    va_end(args);
    if (option != 67 || value != 1UL)
        abort();
    if (getenv("MOCK_KSM_FAIL")) {
        errno = EINVAL;
        return -1;
    }
    return 0;
}
EOF
cc -O2 -Wall -Wextra -Werror -fPIC -shared -Wl,--wrap=prctl \
  -o "$tmp/libeve-mango-poc.so" "$root/scripts/eve-mango-poc.c" "$tmp/mock.c"
cat > "$tmp/probe.c" <<'EOF'
#include <stdlib.h>
int main(void) { return getenv("MANGOHUD_CONFIGFILE") != NULL; }
EOF
cc -Wall -Wextra -Werror "$tmp/probe.c" -o "$tmp/exefile.exe"
cp "$tmp/exefile.exe" "$tmp/launcher.exe"
probe() {
  env -u MANGOHUD_CONFIGFILE LD_PRELOAD="$tmp/libeve-mango-poc.so" \
    EVE_MANGO_POC=0 "$@" 2>&1
}
[[ "$(probe EVE_KSM=0 "$tmp/exefile.exe")" == "" ]]
[[ "$(probe EVE_KSM=1 "$tmp/launcher.exe" exefile.exe)" == "" ]]
[[ "$(probe EVE_KSM=1 "$tmp/exefile.exe")" == *"memory merging enabled"* ]]
[[ "$(probe EVE_KSM=1 MOCK_KSM_FAIL=1 "$tmp/exefile.exe")" == *"PR_SET_MEMORY_MERGE failed"* ]]
echo "KSM constructor opt-in and fail-open smoke test passed"
