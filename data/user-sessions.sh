#!/bin/sh
# Starts, restarts or stops the grinrip user service in the graphical sessions
# open right now, so that the package works without a new login. Run as root by
# the package scripts (debian/grinrip.postinst, debian/grinrip.prerm); never
# fails: at worst, the service starts at the next login.
#
# Usage: user-sessions.sh start|restart|stop
#   start    after the first installation: in the sessions where the service is
#            enabled and the user's systemd knows the display;
#   restart  after an upgrade: where the service is running (a rip in progress
#            goes on: KillMode=process);
#   stop     before the removal.
# apt shows the messages while installing, in the language of the installing
# user (sudo keeps LANG and LANGUAGE); translated with the catalog of grinrip
# (po/, /usr/share/locale). GRINRIP_LOCALE_DIR: other catalog folder (tests).

UNIT=grinrip.service
export TEXTDOMAIN=grinrip
export TEXTDOMAINDIR="${GRINRIP_LOCALE_DIR:-/usr/share/locale}"
if command -v gettext.sh >/dev/null 2>&1; then
    . gettext.sh
else
    eval_gettext() { eval "echo \"$1\""; }  # without gettext-base: English
fi
action="${1:-}"

# Users with an open graphical (x11 or wayland) session, once each.
graphical_users() {
    loginctl list-sessions --no-legend 2>/dev/null | while read -r session _ user _; do
        type="$(loginctl show-session "$session" --property=Type --value 2>/dev/null)"
        state="$(loginctl show-session "$session" --property=State --value 2>/dev/null)"
        case "$type" in
            x11|wayland) [ "$state" = closing ] || echo "$user" ;;
        esac
    done | sort -u
}

# systemctl on the user's own service manager.
user_systemctl() {
    user="$1"
    shift
    timeout 15 systemctl --user --machine="$user@" "$@"
}

# The user's systemd knows the display: the windows of grinrip can open.
has_display() {
    user_systemctl "$1" show-environment 2>/dev/null | grep -q -E '^(DISPLAY|WAYLAND_DISPLAY)='
}

start_for() {
    user="$1"
    user_systemctl "$user" daemon-reload 2>/dev/null
    if ! user_systemctl "$user" is-enabled --quiet "$UNIT" 2>/dev/null; then
        return 1  # disabled by the user
    fi
    if ! has_display "$user"; then
        return 1
    fi
    user_systemctl "$user" start "$UNIT" 2>/dev/null
}

case "$action" in
    start)
        started=0
        for user in $(graphical_users); do
            if start_for "$user"; then
                echo "$(eval_gettext "grinrip started for \$user: insert a video DVD.")"
                started=1
            fi
        done
        if [ "$started" = 0 ]; then
            echo "$(eval_gettext "grinrip will start at the next login.")"
        fi
        ;;
    restart)
        for user in $(graphical_users); do
            user_systemctl "$user" daemon-reload 2>/dev/null
            user_systemctl "$user" try-restart "$UNIT" 2>/dev/null
        done
        ;;
    stop)
        for user in $(graphical_users); do
            user_systemctl "$user" stop "$UNIT" 2>/dev/null
        done
        ;;
    *)
        echo "Usage: $0 start|restart|stop" >&2
        exit 2
        ;;
esac
exit 0
