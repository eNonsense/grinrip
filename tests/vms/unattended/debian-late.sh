#!/bin/sh
# End of the unattended Debian installation (debian.preseed, late_command), in
# the installed system: the account in sudo, and automatic login, since the
# user service of grinrip runs in the desktop session.
set -eu
usermod -aG sudo tester
if [ -d /etc/sddm.conf.d ] || command -v sddm >/dev/null; then  # KDE Plasma
    mkdir -p /etc/sddm.conf.d
    printf '[Autologin]\nUser=tester\nSession=plasma\n' > /etc/sddm.conf.d/grinrip-autologin.conf
fi
if [ -f /etc/gdm3/daemon.conf ]; then  # GNOME
    sed -i 's/^\[daemon\]$/[daemon]\nAutomaticLoginEnable=true\nAutomaticLogin=tester/' /etc/gdm3/daemon.conf
fi
