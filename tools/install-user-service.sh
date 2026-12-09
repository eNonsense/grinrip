#!/bin/sh
# Installs the grinrip user service from the sources, on the development PC,
# until the Debian package does it (step 28): grinrip then starts when a video
# DVD is inserted. With --remove, stops and removes it.
# Run "grinrip.py setup --undo" first on a PC where setup configured
# thunar-volman: otherwise both would start grinrip.
set -e
root="$(cd "$(dirname "$0")/.." && pwd)"
unit="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/grinrip.service"
if [ "$1" = "--remove" ]; then
    systemctl --user disable --now grinrip.service 2>/dev/null || true
    rm -f "$unit"
    systemctl --user daemon-reload
    echo "Removed: $unit"
    exit 0
fi
mkdir -p "$(dirname "$unit")"
sed "s|^ExecStart=/usr/bin/grinrip |ExecStart=/usr/bin/python3 $root/src/grinrip.py |" \
    "$root/data/grinrip.service" > "$unit"
systemctl --user daemon-reload
systemctl --user enable --now grinrip.service
echo "Installed: $unit"
echo "Log: journalctl --user -u grinrip -f"
