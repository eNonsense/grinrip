# Sourced by host.sh: the test of the package in a VM, from its "clean" snapshot.
#
# Back to the fresh system, graphical session opened by automatic login; the
# package installed by apt; the VM restarted (the next login); the test DVD inserted in the virtual drive
# (virsh change-media), as a user would; then grinrip alone: preparation
# window, rip question, encoding with no answer, ejection, films folder.
# Screenshots along the way in $vms/shots/VM (PNG images), and the grinrip
# log at the end: the checklist of docs/testing.md is filled in from them.

RIP_MINUTES=20  # longest wait for the film
QUESTION_SECONDS=10  # delay of the rip question in the test VMs (30 s by default)
# The films ripped (default folder: ~/Vidéos/grinrip), without the hidden work files.
FIND_FILMS="find /home/tester -name '*.mkv' -not -name '.*'"

guest() { python3 "$here/guest.py" "$@"; }

shot() {
    shot_number=$(( shot_number + 1 ))
    # As PNG, whatever libvirt gives (screen.py; it wakes the screen up first)
    python3 "$here/screen.py" "$vm" "$shots/$(printf '%02d' "$shot_number")-$1.png" >/dev/null 2>&1
}

# The package to test: the newest one built by "host.sh package".
latest_package() {
    ls -t "$vms"/grinrip_*_all.deb 2>/dev/null | head -n 1
}

build_package() {
    mkdir -p "$vms"
    GRINRIP_PACKAGE_OUT="$vms" bash "$sources/tests/containers/host.sh" "$sources" --package debian-13
}

# Waits for the desktop opened by automatic login, with the display known to tester's systemd.
wait_for_session() {
    guest wait "$vm" 300 || return 1
    echo "--- waiting for the graphical session of tester"
    guest run "$vm" 330 'for i in $(seq 60); do
        systemctl --user -M tester@ show-environment 2>/dev/null | grep -q -E "^(WAYLAND_)?DISPLAY=" && exit 0
        sleep 5; done; exit 1' \
        || { shot no-session; echo "no graphical session" >&2; return 1; }
    # graphical-session.target is only reported: X11 desktops such as Cinnamon may not start it.
    guest run "$vm" 30 'printf "graphical-session.target: "; systemctl --user -M tester@ is-active graphical-session.target'
    sleep 10  # the desktop finishes drawing
}

# After the installation, a new session, as the user will have at the next login: the
# service must start by itself there (the package only starts it in the sessions already open).
restart_session() {
    echo "--- VM restarted: next login"
    virsh reboot "$vm" >/dev/null || return 1
    sleep 20
    wait_for_session || return 1
    shot desktop-after-restart
    # Up to a minute: under GNOME the display is known before graphical-session.target starts it.
    guest run "$vm" 90 'for i in $(seq 30); do
        systemctl --user -M tester@ is-active --quiet grinrip && break; sleep 2; done
        printf "user service after the restart: "; systemctl --user -M tester@ is-active grinrip'
}

# Back to the fresh system: from the snapshot "desktop" if there is one, taken
# with the memory at the opened desktop, the dependencies of grinrip installed
# (host.sh desktop): no boot, the VM's clock set again; otherwise from "clean",
# booted. GRINRIP_VM_FROM=clean: from "clean" in any case, the system as
# installed (the dependencies of the package then come from the mirrors).
start_clean() {
    virsh destroy "$vm" >/dev/null 2>&1
    if [ "${GRINRIP_VM_FROM:-}" != clean ] && virsh snapshot-info "$vm" desktop >/dev/null 2>&1; then
        virsh snapshot-revert "$vm" desktop || return 1  # running again
        limit_disk_writes "$vm"
        guest wait "$vm" 60 || return 1
        # Otherwise apt may refuse its lists, dated in the future of the VM's clock.
        # Through "date": the guest agent of Mint refuses guest-set-time.
        guest run "$vm" 30 "date -u -s @$(date +%s) >/dev/null" || echo "clock of $vm not set" >&2
        # The desktop was already drawn when the snapshot was taken: no wait for it.
    else
        virsh snapshot-revert "$vm" clean || return 1
        limit_disk_writes "$vm"  # VMs installed before the limit, or a definition saved without it
        virsh start "$vm" >/dev/null || return 1
        wait_for_session || return 1
    fi
    shot desktop
}

install_package() {
    local deb="$1"
    echo "--- apt install ./$(basename "$deb")"
    guest copy "$vm" "$deb" /tmp/grinrip.deb || return 1
    # The lists updated only when something is missing: the snapshot "desktop" has the dependencies.
    guest run "$vm" 1800 'export DEBIAN_FRONTEND=noninteractive
        install() { apt-get install -y -q /tmp/grinrip.deb > /tmp/install.log 2>&1; }
        install || { apt-get update -qq && install; }; status=$?;
        grep -E "^(Setting up grinrip|Paramétrage de grinrip|grinrip )" /tmp/install.log; [ $status -eq 0 ] || tail -n 20 /tmp/install.log; exit $status' \
        || return 1
    guest run "$vm" 30 'printf "user service: "; systemctl --user -M tester@ is-active grinrip'
}

# A shorter question delay than the 30 s of a new installation: the rip starts sooner.
# The test VM's own configuration file, created by grinrip at the start of the session.
short_question_delay() {
    guest run "$vm" 30 "sed -i 's/^dialog_timeout *=.*/dialog_timeout = $QUESTION_SECONDS/' /home/tester/.grinrip_config &&
        grep '^dialog_timeout' /home/tester/.grinrip_config"
}

insert_dvd() {
    local drive
    drive="$(virsh domblklist "$vm" --details | awk '$2 == "cdrom" {print $3; exit}')"
    echo "--- test DVD inserted in $drive"
    virsh change-media "$vm" "$drive" "$vms/test-dvd.iso" --insert --live >/dev/null
}

# Waits for the film, checked every 5 s, with a screenshot every 15 s for the first two minutes, then every minute.
wait_for_film() {
    local second
    for second in $(seq 5 5 $(( RIP_MINUTES * 60 ))); do
        sleep 5
        if { [ "$second" -le 120 ] && [ $(( second % 15 )) -eq 0 ]; } || [ $(( second % 60 )) -eq 0 ]; then
            shot "rip-${second}s"
        fi
        if guest run "$vm" 30 "$FIND_FILMS | grep -q ." >/dev/null 2>&1 \
            && ! guest run "$vm" 30 'pgrep -f "grinrip(\.py)? rip" >/dev/null' >/dev/null 2>&1; then
            return 0
        fi
    done
    echo "no film after $RIP_MINUTES minutes" >&2
    return 1
}

# One film only: a DVD that the desktop mounts again after a failed ejection
# must not be ripped a second time (unejected.py). That second rip started less
# than a second after the ejection: 15 s are enough.
check_single_film() {
    local films
    sleep 5  # the films folder opens
    shot finished
    sleep 10
    films="$(guest run "$vm" 30 "$FIND_FILMS | wc -l")"
    if [ "${films:-0}" -gt 1 ] || guest run "$vm" 30 'pgrep -f "grinrip(\.py)? rip" >/dev/null' >/dev/null 2>&1; then
        echo "the DVD was ripped again: $films films" >&2
        return 1
    fi
}

report() {
    echo "--- films"
    guest run "$vm" 30 "$FIND_FILMS -exec ls -l {} +"
    # An ejection by the VM opens the tray of the virtual drive (the image stays attached).
    printf -- '--- virtual drive: '
    if virsh dumpxml "$vm" | grep -q "tray='open'"; then echo "ejected (tray open)"; else echo "not ejected"; fi
    echo "--- grinrip log"
    guest run "$vm" 30 'cat /home/tester/.cache/grinrip/grinrip.log'
}

test_vm() {
    local deb
    vm="$1"
    deb="$(latest_package)"
    [ -n "$deb" ] || { echo "no package: run \"host.sh package\" first" >&2; return 1; }
    [ -f "$vms/test-dvd.iso" ] || { echo "no test DVD: run \"host.sh dvd\" first" >&2; return 1; }
    shots="$vms/shots/$vm"
    rm -rf "$shots"
    mkdir -p "$shots"
    shot_number=0
    echo "=== $vm: $(basename "$deb")"
    start_clean && install_package "$deb" && restart_session && short_question_delay && insert_dvd && wait_for_film && check_single_film
    local status=$?
    report
    echo "screenshots: $shots"
    switch_off
    return "$status"
}

# The VM switched off after its test: running, each takes MEMORY_MB, and a few
# exhaust the host's memory. Its disk keeps the state of the end of the test.
switch_off() {
    local second
    virsh shutdown "$vm" >/dev/null 2>&1 || return 0
    for second in $(seq 60); do
        [ "$(virsh domstate "$vm" 2>/dev/null)" = "shut off" ] && { echo "--- VM switched off"; return 0; }
        sleep 1
    done
    virsh destroy "$vm" >/dev/null 2>&1 && echo "--- VM switched off (forced)"
}

# The test of the VMs $@, as many at a time as the host can run (vm_capacity;
# GRINRIP_VM_PARALLEL sets another number): each test also written to
# $vms/logs/test-VM.log. With several at a time, the logs are shown at the end,
# VM by VM, so that they do not mix.
test_vms() {
    run_tests test_vm test "$@"
}

# FUNCTION run on the VMs $@ (test_vm, front_vm…), KIND naming their logs.
run_tests() {
    local function="$1" kind="$2" parallel vm_name failed=0 pid
    shift 2
    [ "$#" -gt 0 ] || { echo "no VM named: give the VMs to test" >&2; return 1; }
    parallel="${GRINRIP_VM_PARALLEL:-$(vm_capacity)}"
    [ "$#" -lt "$parallel" ] && parallel=$#
    [ "$#" -gt 1 ] && echo "=== $# VMs, $parallel at a time"
    declare -A tests  # process -> VM
    mkdir -p "$vms/logs"
    if [ "$parallel" -le 1 ]; then
        for vm_name in "$@"; do
            "$function" "$vm_name" 2>&1 | tee "$vms/logs/$kind-$vm_name.log"
            [ "${PIPESTATUS[0]}" -eq 0 ] || failed=1
        done
        return "$failed"
    fi
    for vm_name in "$@"; do
        while [ "$(jobs -rp | wc -l)" -ge "$parallel" ]; do wait -n; done
        echo "=== $vm_name: $kind started, log $vms/logs/$kind-$vm_name.log"
        "$function" "$vm_name" >"$vms/logs/$kind-$vm_name.log" 2>&1 &
        tests[$!]="$vm_name"
        sleep 30  # the start of the next VM after the busiest moment of this one
    done
    for pid in "${!tests[@]}"; do
        if wait "$pid"; then echo "=== ${tests[$pid]}: $kind passed"
        else echo "=== ${tests[$pid]}: $kind failed"; failed=1; fi
    done
    for vm_name in "$@"; do cat "$vms/logs/$kind-$vm_name.log"; done
    return "$failed"
}
