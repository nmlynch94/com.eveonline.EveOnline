#!/bin/sh
# The controller atomically claims the session bus name or forwards to its owner.
exec /app/bin/eve-controller eve "${1:-}"
