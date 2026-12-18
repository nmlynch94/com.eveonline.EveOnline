#!/bin/sh
# Detect the Steam client before UMU initializes its own Steam environment.
if [ "${SteamClientLaunch:-}" = "1" ] || { [ -n "${SteamGameId:-}" ] && [ "${SteamGameId:-}" != "0" ]; }; then
    exec /app/bin/eve-run-internal "${1:-}"
fi

# The controller atomically claims the session bus name or forwards to its owner.
exec /app/bin/eve-controller eve "${1:-}"
