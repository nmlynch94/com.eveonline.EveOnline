#!/bin/bash
set -euo pipefail
# Migration only: restore a previously substituted PE. No new edits to EVE.
target="${EVE_MANGO_EXEFILE:-}"
[[ -n "$target" ]] || exit 0
if [[ "$(basename "$target")" != exefile.exe || ! -f "$target" || -L "$target" ]]; then
  echo "Cannot verify previous exefile target: $target" >&2
  exit 1
fi
backup="$(dirname "$target")/exefile.poc-original.exe"
exec 9>"$(dirname "$target")/.eve-mango-poc.lock"
flock -x 9
if grep -aq '^# EVE_MANGO_POC_WRAPPER$' "$target"; then
  [[ -f "$backup" && ! -L "$backup" && "$(head -c2 "$backup")" == MZ ]] || {
    echo "Original exefile backup missing or invalid: $backup" >&2
    exit 1
  }
  mv -f -- "$backup" "$target"
elif [[ -e "$backup" ]]; then
  echo "Existing exefile backup; inspect manually (launcher may have updated the client)" >&2
fi
