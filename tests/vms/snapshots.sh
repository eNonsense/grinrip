# Sourced by host.sh: the snapshots of the VMs beyond "clean" (install.sh).

# Waits, 10 minutes at most, until the drive of the VMs is below $1 °C (before a large write).
wait_cool() {
    local minute temperature
    for minute in $(seq 10); do
        temperature="$(disk_celsius)"
        [ -z "$temperature" ] && return 0
        [ "$temperature" -lt "$1" ] && { echo "--- disk at $temperature °C"; return 0; }
        echo "--- disk at $temperature °C: waiting a minute"
        sleep 60
    done
}

# Snapshot "desktop", with the memory: the VM started from "clean", the
# dependencies of grinrip installed, restarted once (the welcome windows only
# show at the first login), at its desktop (Escape leaves GNOME's overview).
# The tests start from it in seconds, without booting, and install grinrip
# without downloading anything (start_clean). Saving the memory writes a few GB
# at once: one VM at a time, the drive cool first.
desktop_snapshot() {
    vm="$1"
    virsh snapshot-info "$vm" clean >/dev/null 2>&1 || { echo "$vm: no snapshot \"clean\"" >&2; return 1; }
    shots="$vms/shots/$vm-desktop"
    rm -rf "$shots"
    mkdir -p "$shots"
    shot_number=0
    echo "=== $vm: snapshot \"desktop\""
    virsh destroy "$vm" >/dev/null 2>&1
    virsh snapshot-delete "$vm" desktop >/dev/null 2>&1
    virsh snapshot-revert "$vm" clean || return 1
    limit_disk_writes "$vm"
    virsh start "$vm" >/dev/null || return 1
    wait_for_session && install_dependencies || { switch_off; return 1; }
    echo "--- restarted: second login"
    virsh reboot "$vm" >/dev/null
    sleep 20
    wait_for_session || { switch_off; return 1; }
    python3 "$here/control.py" key "$vm" esc 2>/dev/null
    sleep 20  # the tasks of the session start settle
    shot desktop
    save_desktop
}

# The snapshot "desktop" taken again, with the dependencies of the latest package
# added, without booting: for a VM whose "desktop" was taken without them.
complete_desktop() {
    vm="$1"
    virsh snapshot-info "$vm" desktop >/dev/null 2>&1 || { echo "$vm: no snapshot \"desktop\"" >&2; return 1; }
    shots="$vms/shots/$vm-desktop"
    rm -rf "$shots"
    mkdir -p "$shots"
    shot_number=0
    echo "=== $vm: snapshot \"desktop\" completed"
    start_clean && install_dependencies || { switch_off; return 1; }
    virsh snapshot-delete "$vm" desktop >/dev/null || { switch_off; return 1; }
    save_desktop
}

# The running VM saved as its snapshot "desktop", with the memory, then switched off.
save_desktop() {
    wait_cool 70
    virsh snapshot-create-as "$vm" desktop "desktop opened, with the memory" >/dev/null \
        && echo "$vm: snapshot \"desktop\""
    local status=$?
    switch_off
    return "$status"
}

# The dependencies and recommendations of the latest package, from the mirrors
# (libdvd-pkg builds libdvdcss): installing grinrip then downloads nothing.
install_dependencies() {
    local deb
    deb="$(latest_package)"
    [ -n "$deb" ] || { echo "no package: run \"host.sh package\" first" >&2; return 1; }
    echo "--- dependencies of $(basename "$deb")"
    guest copy "$vm" "$deb" /tmp/grinrip.deb || return 1
    guest run "$vm" 1800 'export DEBIAN_FRONTEND=noninteractive; needs="$(dpkg-deb -f /tmp/grinrip.deb Depends)"
        recommends="$(dpkg-deb -f /tmp/grinrip.deb Recommends)"
        apt-get update -qq && apt-get satisfy -y -q "$needs${recommends:+, $recommends}" > /tmp/dependencies.log 2>&1
        status=$?; grep -c "^Setting up\|^Paramétrage" /tmp/dependencies.log | sed "s/^/packages installed: /"
        [ $status -eq 0 ] || tail -n 20 /tmp/dependencies.log; rm -f /tmp/grinrip.deb; exit $status'
}

# Changes the fresh system of the VM (switched off): back to "clean", then
# virt-customize with the options $2..., then "clean" taken again; "desktop", now
# out of date, removed (host.sh desktop makes it again).
customize_vm() {
    local name="$1"
    shift
    [ "$(virsh domstate "$name" 2>/dev/null | head -n 1)" = "shut off" ] || {
        echo "$name must exist and be switched off" >&2; return 1; }
    virsh snapshot-revert "$name" clean || return 1
    virt-customize -q -a "$vms/disks/$name.qcow2" "$@" || return 1
    virsh snapshot-delete "$name" desktop >/dev/null 2>&1
    virsh snapshot-delete "$name" clean >/dev/null 2>&1
    virsh snapshot-create-as "$name" clean "fresh installation" >/dev/null && echo "$name changed, snapshot \"clean\""
}
