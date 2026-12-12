# Sourced by host.sh: "Always do this" with "Rip with grinrip" in the window of
# Nemo or Caja (step 32 of PLAN.md, docs/detection-behaviour.md). The desktop
# then starts grinrip itself when a video DVD is inserted: the user service
# must hold back, so that there is one rip, and one question, with its countdown.
#
# The settings are those that the window writes when "Always do this" is
# ticked (seen in the VMs): video DVDs added to autorun-x-content-start-app,
# grinrip-rip.desktop their default application. Then the scenario of
# test_vm, without anybody: one start "from the desktop" in grinrip's log.

# Schema of the automatic start settings, by family of machines (system/autorun.py).
autorun_schema() {
    case "$1" in
        *cinnamon*) echo org.cinnamon.desktop.media-handling ;;
        *mate*) echo org.mate.media-handling ;;
        *) return 1 ;;
    esac
}

always_rip_with_grinrip() {
    local schema="$1"
    echo "--- \"Always do this\": Rip with grinrip"
    guest run "$vm" 30 "as() { runuser -u tester -- env DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus \"\$@\"; }
        as gsettings set $schema autorun-x-content-start-app \"['x-content/unix-software', 'x-content/video-dvd']\" &&
        as gio mime x-content/video-dvd grinrip-rip.desktop >/dev/null && as gio mime x-content/video-dvd | head -n 1"
}

# Exactly one start of grinrip, by the desktop.
check_started_by_the_desktop() {
    local starts
    starts="$(guest run "$vm" 30 'grep -c "INFO    Started" /home/tester/.cache/grinrip/grinrip.log')"
    if [ "$starts" != 1 ] || ! guest run "$vm" 30 'grep -q "Started from the desktop" /home/tester/.cache/grinrip/grinrip.log'; then
        echo "expected one start, by the desktop: $starts starts" >&2
        return 1
    fi
    echo "--- one start, by the desktop"
}

always_vm() {
    local deb schema
    vm="$1"
    schema="$(autorun_schema "$vm")" || { echo "$vm: no window of the file manager on insertion" >&2; return 1; }
    deb="$(latest_package)"
    [ -n "$deb" ] || { echo "no package: run \"host.sh package\" first" >&2; return 1; }
    shots="$vms/shots/$vm-always"
    rm -rf "$shots"
    mkdir -p "$shots"
    shot_number=0
    echo "=== $vm: \"Always do this\" with Rip with grinrip"
    start_clean && install_package "$deb" && restart_session && short_question_delay \
        && always_rip_with_grinrip "$schema" && insert_dvd && wait_for_film && check_single_film \
        && check_started_by_the_desktop
    local status=$?
    report
    echo "screenshots: $shots"
    switch_off
    return "$status"
}
