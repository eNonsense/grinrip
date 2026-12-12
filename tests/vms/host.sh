#!/bin/bash
# Runs on the test host (docs/testing.md): the desktop virtual machines of
# step 31, in libvirt's session mode (qemu:///session): the VMs belong to the
# test account, without a system daemon or bridged network.
#
# Usage: host.sh SOURCES COMMAND [VM...]
#   list            the VMs of tests/vms/machines and their state
#   status          what each VM is doing, and the downloads (watch -n 10 run.sh status)
#   install VM...   unattended installation, then snapshot "clean"
#   remove VM...    removes the VM and its disk
#   finish VM...    after an installation by hand (LMDE): guest agent, then snapshot "clean"
#   dvd             builds the test DVD image, test-dvd.iso (make_test_dvd.sh)
#   package         builds the package (container tests of Debian 13), kept for the VMs
#   test VM...      the package in the VM, from its "clean" snapshot, then the VM
#                   switched off (scenario.sh); as many VMs at a time as the host can
#                   run (memory and processors), or GRINRIP_VM_PARALLEL
#   desktop VM...   snapshot "desktop", with the memory, at the opened desktop, the
#                   dependencies of grinrip installed: the tests start from it without
#                   booting (one VM at a time)
#   complete VM...  snapshot "desktop" taken again with the dependencies of the latest
#                   package, without booting
#   customize VM OPTION...  the fresh system changed with virt-customize, "clean" taken again
#   front VM...     the rip question while text is typed in an editor in front (front.sh)
#   always VM...    "Always do this" with Rip with grinrip (Nemo, Caja): one rip, started
#                   by the desktop (always.sh)
#   shot VM         screenshot, as PNG: $vms/view/VM.png (screen.py)
#   click VM X Y [left|right|middle] [double], move VM X Y, scroll VM X Y up|down [N],
#   key VM COMBO..., type VM TEXT
#                   mouse and keyboard of the VM, X Y in pixels of the screenshot (control.py)
# GRINRIP_VMS: folder of the disks and images (default ~/grinrip-vms).
set -u
sources="$(cd "$1" && pwd)" || exit 2
shift
here="$sources/tests/vms"
vms="${GRINRIP_VMS:-$HOME/grinrip-vms}"
export LIBVIRT_DEFAULT_URI=qemu:///session

source "$here/iso.sh"
source "$here/install.sh"
source "$here/scenario.sh"
source "$here/front.sh"
source "$here/always.sh"
source "$here/snapshots.sh"

list_vms() {
    local name state
    for name in $(grep -v -E '^\s*(#|$)' "$here/machines" | awk '{print $1}'); do
        state="$(virsh domstate "$name" 2>/dev/null | head -n 1)" || state=""
        printf '%-20s %s\n' "$name" "${state:-not installed}"
    done
}

# One line per VM: state, what runs in it (installation or test, for how long),
# size of its disk; then the downloads in progress. For: watch -n 10 run.sh status
status_vms() {
    local name state activity started disk shots
    printf '%-20s %-10s %-30s %s\n' VM STATE ACTIVITY DISK
    for name in $(grep -v -E '^\s*(#|$)' "$here/machines" | awk '{print $1}'); do
        state="$(virsh domstate "$name" 2>/dev/null | head -n 1)"
        [ -n "$state" ] || { printf '%-20s %s\n' "$name" "not installed"; continue; }
        activity="-"
        started="$(pgrep -f "virt-install --name $name " | head -n 1)"
        if [ -n "$started" ]; then
            activity="installing for $(ps -o etime= -p "$started" | tr -d ' ')"
        elif [ -d "$vms/shots/$name" ] && pgrep -f "host.sh .* test .*$name" >/dev/null; then
            shots="$(ls "$vms/shots/$name" | tail -n 1)"
            activity="testing: ${shots%.*}"
        elif virsh snapshot-info "$name" clean >/dev/null 2>&1; then
            activity="installed (snapshot clean)"
        fi
        disk="$(du -h "$vms/disks/$name.qcow2" 2>/dev/null | cut -f1)"
        printf '%-20s %-10s %-30s %s\n' "$name" "$state" "$activity" "${disk:--}"
    done
    for started in $(pgrep -f "curl -fL --retry 3"); do
        echo "download: $(ps -o args= -p "$started" | awk '{print $NF}' | xargs basename)" \
             "$(du -h "$(ps -o args= -p "$started" | awk '{for (i = 1; i < NF; i++) if ($i == "-o") print $(i + 1)}')" | cut -f1)"
    done
    printf 'host: %s, memory free %s\n' "$(uptime | sed 's/.*load/load/')" "$(free -h | awk '/^Mem/ {print $7}')"
    echo "VMs at a time: $(vm_capacity) (memory and processors of the host)"
    disk_temperature
}

# Temperature of the drive holding the VMs (smartctl, through sudo without password),
# if it can be read: an SSD in a small host overheats under long writes (docs/testing.md).
disk_temperature() {
    local temperature
    temperature="$(disk_celsius)"
    [ -n "$temperature" ] && printf 'disk of the VMs: %s, %s °C%s\n' "$(vm_drive)" "$temperature" \
        "$( [ "$temperature" -ge 75 ] && echo " (hot: wait before an installation)")"
}

vm_drive() {
    lsblk -no PKNAME "$(df --output=source "$vms/" | tail -n 1)" 2>/dev/null | head -n 1
}

# The temperature alone, empty if it cannot be read.
disk_celsius() {
    local device
    device="$(vm_drive)"
    [ -n "$device" ] && sudo -n smartctl -A "/dev/$device" 2>/dev/null \
        | awk '/Temperature_Celsius|^Temperature:/ {print ($10 != "" ? $10 : $2); exit}'
}

# After an installation by hand (LMDE), VM switched off: installer image removed,
# guest agent and setup of finish_mint, then the snapshot "clean" (replaced if there is one).
finish_vm() {
    [ "$(virsh domstate "$1" 2>/dev/null | head -n 1)" = "shut off" ] || {
        echo "$1 must exist and be switched off" >&2; return 1; }
    eject_installer "$1"
    finish_mint "$1" || return 1
    virsh snapshot-delete "$1" desktop >/dev/null 2>&1  # out of date
    virsh snapshot-delete "$1" clean >/dev/null 2>&1
    virsh snapshot-create-as "$1" clean "fresh installation" >/dev/null && echo "$1 finished, snapshot \"clean\""
}

# Builds $vms/test-dvd.iso in a Debian container (make_test_dvd.sh), with the
# test account's rootless Docker, like the container tests.
make_test_dvd() {
    local socket="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/docker.sock"
    [ -z "${DOCKER_HOST:-}" ] && [ -S "$socket" ] && export DOCKER_HOST="unix://$socket"
    mkdir -p "$vms"
    docker run --rm --label grinrip=test -v "$here/make_test_dvd.sh:/make_test_dvd.sh:ro" -v "$vms:/out" \
        debian:13 bash /make_test_dvd.sh
}

# Removes the VM and its own disk only: --remove-all-storage would also delete
# the images in its drives (installer, test DVD).
remove_vm() {
    virsh destroy "$1" >/dev/null 2>&1
    virsh undefine "$1" --snapshots-metadata >/dev/null || return 1
    rm -f "$vms/disks/$1.qcow2"
    echo "$1 removed"
}

command="${1:-list}"
shift || true
status=0
case "$command" in
    list) list_vms ;;
    status) status_vms ;;
    install) for vm in "$@"; do install_vm "$vm" || status=1; done ;;
    remove) for vm in "$@"; do remove_vm "$vm" || status=1; done ;;
    finish) for vm in "$@"; do finish_vm "$vm" || status=1; done ;;
    dvd) make_test_dvd || status=1 ;;
    package) build_package || status=1 ;;
    test) test_vms "$@" || status=1 ;;
    front) run_tests front_vm front "$@" || status=1 ;;
    always) run_tests always_vm always "$@" || status=1 ;;
    desktop) for vm in "$@"; do desktop_snapshot "$vm" || status=1; done ;;
    complete) for vm in "$@"; do complete_desktop "$vm" || status=1; done ;;
    customize) customize_vm "$@" || status=1 ;;
    shot) python3 "$here/screen.py" "$1" "$vms/view/$1.png" || status=1 ;;
    click|move|scroll|key|type) python3 "$here/control.py" "$command" "$@" || status=1 ;;
    *) echo "unknown command: $command" >&2; status=2 ;;
esac
exit "$status"
