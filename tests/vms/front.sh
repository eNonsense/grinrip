# Sourced by host.sh: the rip question while the user works in another window
# (step 32 of PLAN.md, docs/detection-behaviour.md). Under Wayland, no
# application can keep its window above the others: does the question open
# behind the window in use, or without the keyboard focus?
#
# From the "clean" snapshot: the package installed; the notification turned
# off if asked (GRINRIP_NOTIFICATION=off in the user service), to watch the
# window alone; the desktop's text editor opened in front; then text typed in
# it, as a user would, while the DVD is inserted and until the question gets an
# answer. Screenshots every 6 s in $vms/shots/VM-front. The verdict on the
# focus comes from grinrip's log ("Rip question: window active"); whether the
# question is in front or behind, from the screenshots.

FRONT_SECONDS=150  # longest wait for an answer to the question
EDITORS="gnome-text-editor kwrite kate xed pluma mousepad gedit"

# Session type of tester: wayland or x11.
session_type() {
    guest run "$vm" 30 'for session in $(loginctl list-sessions --no-legend | awk '"'"'$3 == "tester" {print $1}'"'"'); do
        loginctl show-session "$session" -p Type --value; done | grep -m 1 -E "wayland|x11"'
}

# The user service restarted without the notification (the rips it starts inherit its environment).
notification_off() {
    echo "--- notification turned off"
    guest run "$vm" 30 'systemctl --user -M tester@ set-environment GRINRIP_NOTIFICATION=off &&
        systemctl --user -M tester@ restart grinrip && systemctl --user -M tester@ is-active grinrip'
}

# The editor opened, then clicked in its middle (the middle of the screen), so
# that it has the keyboard focus. Escape first leaves GNOME's overview, which
# shows at login and would take the typing for a search.
open_editor() {
    local size
    python3 "$here/control.py" key "$vm" esc 2>/dev/null
    sleep 2
    guest run "$vm" 60 "for editor in $EDITORS; do command -v \$editor >/dev/null && break; done
        echo \"--- in front: \$editor\"
        sudo -u tester touch /tmp/front.txt
        systemd-run --user -M tester@ --collect --quiet \$editor /tmp/front.txt" || return 1
    sleep 10
    size="$(python3 "$here/screen.py" "$vm" "$vms/view/$vm.png" | awk '{print $2}')"
    python3 "$here/control.py" click "$vm" $(( ${size%x*} / 2 )) $(( ${size#*x} / 2 )) 2>/dev/null
    sleep 2
    shot editor
}

# Lines of grinrip's log that match $1 (extended regex), none if there is no log yet.
log_lines() {
    guest run "$vm" 30 "grep -E '$1' /home/tester/.cache/grinrip/grinrip.log 2>/dev/null" 2>/dev/null
}

# Types in the VM every 2 s until the question is answered. If the typing went
# into the question, its countdown stopped: after 40 s without an answer, Escape
# answers "No".
type_until_answer() {
    local second shown=""
    for second in $(seq 2 2 "$FRONT_SECONDS"); do
        python3 "$here/control.py" type "$vm" "dvd " 2>/dev/null
        sleep 2
        [ $(( second % 6 )) -eq 0 ] || continue
        shot "front-${second}s"
        log_lines "Rip question answered" | grep -q . && return 0
        if [ -z "$shown" ]; then
            log_lines "Rip question shown" | grep -q . && shown="$second"
        elif [ $(( second - shown )) -ge 40 ]; then
            echo "--- no answer 40 s after the question: Escape"
            python3 "$here/control.py" key "$vm" esc 2>/dev/null
            sleep 4
            shot after-escape
            return 0
        fi
    done
    echo "no question after $FRONT_SECONDS s" >&2
    return 1
}

front_report() {
    local focus
    echo "--- grinrip log"
    log_lines "Started|Rip question|Rip refused|Planned encoding"
    if log_lines "Rip question: window active" | grep -q .; then
        focus="the question got the keyboard focus"
    else
        focus="the question never had the keyboard focus"
    fi
    echo "=== $vm, $session session, notification $notification: $focus (in front or behind: see the screenshots)"
}

front_vm() {
    local deb session notification="${GRINRIP_VM_NOTIFICATION:-on}"
    vm="$1"
    deb="$(latest_package)"
    [ -n "$deb" ] || { echo "no package: run \"host.sh package\" first" >&2; return 1; }
    shots="$vms/shots/$vm-front"
    rm -rf "$shots"
    mkdir -p "$shots"
    shot_number=0
    echo "=== $vm: question with an application in front, notification $notification"
    # Restarted after the installation, as in test_vm: the welcome windows of
    # GNOME and KDE only show at the first login.
    start_clean && install_package "$deb" && restart_session || { switch_off; return 1; }
    session="$(session_type)"
    echo "--- session: $session"
    [ "$notification" = off ] && { notification_off || { switch_off; return 1; }; }
    open_editor && insert_dvd && type_until_answer
    local status=$?
    front_report
    echo "screenshots: $shots"
    switch_off
    return "$status"
}
