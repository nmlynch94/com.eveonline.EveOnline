#!/bin/bash
set -euo pipefail
# Explicit path avoids accidentally modifying other installations.
target="${EVE_MANGO_EXEFILE:-}"
if [[ -z "$target" ]]; then
  if [[ "${EVE_MANGO_POC:-0}" == 1 ]]; then
    echo "Set EVE_MANGO_EXEFILE to the installed exefile.exe path" >&2
    exit 1
  fi
  exit 0
fi
[[ "$(basename "$target")" == exefile.exe && -f "$target" && ! -L "$target" ]] || exit 1
backup="$(dirname "$target")/exefile.poc-original.exe"
exec 9>"$(dirname "$target")/.eve-mango-poc.lock"
flock -x 9
if [[ "${EVE_MANGO_POC:-0}" != 1 ]]; then
  if grep -aq '^# EVE_MANGO_POC_WRAPPER$' "$target"; then
    [[ -f "$backup" ]] || exit 1
    mv -f -- "$backup" "$target"
  fi
  exit 0
fi
if grep -aq '^# EVE_MANGO_POC_WRAPPER$' "$target"; then
  [[ -f "$backup" ]] || exit 1
  exit 0
fi
# Refuse to overwrite a backup if the launcher updated the executable.
[[ ! -e "$backup" ]] || { echo "Existing backup; inspect launcher update before proceeding" >&2; exit 1; }
[[ "$(head -c2 "$target")" == MZ ]] || exit 1
cp -p -- "$target" "$backup"
tmp="$(mktemp "$(dirname "$target")/.exefile-poc.XXXXXX")"
trap 'rm -f -- "$tmp"' EXIT
install -m755 /app/bin/exefile-poc.sh "$tmp"
mv -f -- "$tmp" "$target"
