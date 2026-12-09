#!/bin/sh
# Runs as root in the "clean" image (the bare distribution): installs the
# package of /out with apt, which resolves its dependencies (and its
# recommendations, as on a real system), then the test tools, then runs the
# tests and "grinrip check" on the installed code, as the tester user.
set -u

# apt-get install with up to three tries, a minute apart (mirror out of sync,
# name resolution failing for a while); its output goes to the log given.
apt_get_install() {
    log="$1"
    shift
    for wait in 0 60 60; do
        sleep "$wait"
        apt-get update -qq >"$log" 2>&1 && apt-get install -y -q "$@" >>"$log" 2>&1 && return 0
    done
    tail -n 30 "$log"
    return 1
}

echo "--- apt install ./grinrip_*.deb"
apt_get_install /tmp/install.log /out/grinrip_*_all.deb || exit 1
grep -E '^(Setting up grinrip|grinrip )' /tmp/install.log
test -L /etc/systemd/user/graphical-session.target.wants/grinrip.service \
    && echo "user service enabled for every user" \
    || { echo "user service not enabled"; exit 1; }

# Test tools only, after the package: they must not hide a missing dependency.
echo "--- test tools"
apt_get_install /tmp/tools.log --no-install-recommends xvfb xauth gettext || exit 2
su tester -c "sh /src/tests/containers/in_container.sh installed"
