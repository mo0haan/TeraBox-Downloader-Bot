#!/usr/bin/env bash
# Quick-start with auto-restart loop (for environments without systemd,
# e.g. testing, containers, shared hosts). For real 24/7 on a VPS,
# use deploy/install.sh instead.
cd "$(dirname "$0")"
echo "Starting Downloader bot (auto-restart loop). Ctrl+C to stop."
while true; do
    python3 main.py
    echo "[$(date)] Bot exited (code $?). Restarting in 5s..." | tee -a downloader.log
    sleep 5
done
