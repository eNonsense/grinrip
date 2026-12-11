#!/bin/sh
# Installs the grinrip user service from the sources, on a development PC
# without the Debian package (which installs it itself): grinrip then starts
# when a video DVD is inserted. With --remove, stops and removes it.
# Not with the package installed: both would start grinrip.
set -e
root="$(cd "$(dirname "$0")/.." && pwd)"
unit="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/grinrip.service"
# Starts the service at login on the X11 desktops without graphical-session.target (Cinnamon…)
autostart="${XDG_CONFIG_HOME:-$HOME/.config}/autostart/grinrip.desktop"
if [ "$1" = "--remove" ]; then
    systemctl --user disable --now grinrip.service 2>/dev/null || true
    rm -f "$unit" "$autostart"
    systemctl --user daemon-reload
    echo "Removed: $unit $autostart"
    exit 0
fi
mkdir -p "$(dirname "$unit")"
sed "s|^ExecStart=/usr/bin/grinrip |ExecStart=/usr/bin/python3 $root/src/grinrip.py |" \
    "$root/data/grinrip.service" > "$unit"
mkdir -p "$(dirname "$autostart")"
cp "$root/data/autostart/grinrip.desktop" "$autostart"
systemctl --user daemon-reload
systemctl --user enable --now grinrip.service
echo "Installed: $unit $autostart"
echo "Log: journalctl --user -u grinrip -f"
