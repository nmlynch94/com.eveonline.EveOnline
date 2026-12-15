#!/bin/bash
# Run from the host or with: flatpak run --command=eve-collect-logs com.eveonline.EveOnline
set -euo pipefail
umask 077

app_id=com.eveonline.EveOnline
if [[ "${FLATPAK_ID:-}" == "$app_id" ]]; then
  data_dir="${XDG_DATA_HOME:?XDG_DATA_HOME is not set}"
  output_dir="${1:-$data_dir}"
else
  data_dir="$HOME/.var/app/$app_id/data"
  output_dir="${1:-$PWD}"
fi

if [[ $# -gt 1 || ! -d "$output_dir" ]]; then
  echo "Usage: $0 [existing-output-directory]" >&2
  exit 1
fi

tmp="$(mktemp -d)"
archive=""
trap 'rm -rf "$tmp"; if [[ -n "$archive" ]]; then rm -f "$archive"; fi' EXIT

# Snapshot only the known log files. Do not archive the Wine prefix, game data,
# environment variables, account information or arbitrary files in the app.
count=0
for name in controller controller-startup eve-launcher eve-o-preview; do
  for suffix in '' .1 .2 .3; do
    file="$data_dir/logs/$name.log$suffix"
    if [[ -f "$file" && ! -L "$file" ]]; then
      if cp -- "$file" "$tmp/$name.log$suffix"; then
        count=$((count + 1))
      else
        rm -f -- "$tmp/$name.log$suffix"
        echo "Warning: could not snapshot $name.log$suffix (possibly rotated)" >&2
      fi
    fi
  done
done

{
  printf 'Collected (UTC): %s\n' "$(date -u +%FT%TZ)"
  printf 'Application: %s\n' "$app_id"
  printf 'System: %s\n' "$(uname -srm)"
  if [[ -f /.flatpak-info ]]; then
    grep -E '^(name|runtime|branch|app-commit|runtime-commit)=' /.flatpak-info || true
    if [[ -f /app/opt/proton/version ]]; then
      printf 'Bundled Proton: '
      cat /app/opt/proton/version
    fi
  elif command -v flatpak >/dev/null 2>&1; then
    printf 'Flatpak: '
    flatpak --version || true
    printf 'App commit: '
    flatpak info --show-commit "$app_id" || true
    printf 'Runtime: '
    flatpak info --show-runtime "$app_id" || true
  fi
  printf 'Log files collected: %d\n' "$count"
} > "$tmp/system-info.txt"

archive="$(mktemp --suffix=.tar.gz "$output_dir/eve-online-logs-$(date -u +%Y%m%d-%H%M%S)-XXXXXX")"
tar -czf "$archive" -C "$tmp" .
result="$archive"
archive=""

if (( count == 0 )); then
  echo "Warning: no application logs found yet." >&2
fi
echo "Diagnostic bundle: $result"
echo "Review the logs for personal or authentication information before sharing." >&2
