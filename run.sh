#!/bin/bash
# Update the display once. Cron runs this every minute. Add --preview to skip the screen.
cd "$(dirname "$(readlink -f "$0")")" || exit 1
if [[ ! -f config.env ]]; then
    echo "config.env is missing. Run ./install.sh first." >&2
    exit 1
fi
set -a; . ./config.env; set +a

# Skip this turn if the last update is still going, and never hang forever.
exec 9>.lock
flock -n 9 || { echo "Another update is still running, skipping."; exit 0; }
timeout 120 "${PYTHON:-/usr/bin/python3}" display.py "$@"
