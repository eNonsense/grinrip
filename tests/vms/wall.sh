#!/bin/bash
# Wall of the test VMs on the test host's own screen (docs/testing.md): one
# virt-viewer window per VM, tiled, as many as the host can run at a time, run in the graphical session of an
# account of the test host (not the test account), which reaches the libvirt
# session of the test account over SSH to localhost, through the alias
# grinrip-vms of its ~/.ssh/config (virt-viewer opens its own SSH tunnel for
# the display, which only reads the key from there):
#   Host grinrip-vms
#       HostName localhost
#       User grinrip-test
#       IdentityFile ~/.ssh/grinrip_vms
#       IdentitiesOnly yes
#       StrictHostKeyChecking accept-new
#
# Shown: the running VMs first, then the others (each waits for its VM to start),
# by name, as many as the host can run at a time (its memory and processors, read
# through libvirt: same rule as vm_capacity in install.sh). Every 10 s: a viewer that closed is reopened, the choice
# of VMs is updated (a VM started replaces one shut off) and the windows tiled again.
#
# GRINRIP_WALL_SSH:     the SSH alias that reaches it (default grinrip-vms)
# GRINRIP_WALL_TILES:   number of windows (default: what the host can run)
# GRINRIP_WALL_COLUMNS: (default: side by side up to 3 windows, 2 for 4, then 3)
set -u

alias="${GRINRIP_WALL_SSH:-grinrip-vms}"
# No socket path: virt-ssh-helper (libvirt 6.8 or later) starts the libvirt
# session of the test account when it is not running (it stops when idle).
uri="qemu+ssh://$alias/session"
declare -A viewers  # VM -> process of its viewer

# The VMs the host can run at a time: as vm_capacity in install.sh (4 GB and 2
# processors per VM, 4 GB left to the host); at least 1.
vm_capacity() {
    LC_ALL=C virsh -c "$uri" nodeinfo 2>/dev/null | awk '
        /^CPU\(s\):/ {cpus = $2} /^Memory size:/ {mb = int($3 / 1024)}
        END {n = int((mb - 4096) / 4096); c = int(cpus / 2); if (c < n) n = c; if (n < 1) n = 1; print n}'
}

# Until libvirt answers (the session of the test account starts on demand).
until tiles="${GRINRIP_WALL_TILES:-$(vm_capacity)}" && virsh -c "$uri" uri >/dev/null 2>&1; do sleep 10; done
if [ "$tiles" -le 3 ]; then columns="${GRINRIP_WALL_COLUMNS:-$tiles}"
elif [ "$tiles" -le 4 ]; then columns="${GRINRIP_WALL_COLUMNS:-2}"
else columns="${GRINRIP_WALL_COLUMNS:-3}"; fi

vms_running_first() {
    local running all
    running="$(virsh -c "$uri" list --name 2>/dev/null | sed '/^$/d' | sort)" || return 1
    all="$(virsh -c "$uri" list --all --name 2>/dev/null | sed '/^$/d' | sort)" || return 1
    { echo "$running"; comm -23 <(echo "$all") <(echo "$running"); } | sed '/^$/d' | head -n "$tiles"
}

# The usable area of the desktop, without its panels: X Y WIDTH HEIGHT.
work_area() {
    wmctrl -d 2>/dev/null | awk '$2 == "*" {for (i = 1; i < NF; i++) if ($i == "WA:") {print $(i + 1), $(i + 2); exit}}' \
        | tr ',x' '  '
}

# Places the window of each VM in its cell, in the order of the list. The windows
# are found by the process of their viewer: virt-viewer 7 cannot set their title.
tile() {
    local left top width height cell_width cell_height rows index=0 vm window
    read -r left top width height < <(work_area) || return
    rows=$(( (tiles + columns - 1) / columns ))
    cell_width=$(( width / columns ))
    cell_height=$(( height / rows ))
    for vm in "$@"; do
        # The title bar is added by the window manager: the window gets the rest of the cell
        window="$(wmctrl -lp | awk -v pid="${viewers[$vm]:-0}" '$3 == pid {print $1; exit}')"
        # A viewer waiting for its VM is only titled "Virt Viewer": named here
        [ -n "$window" ] && [ "$(xprop -id "$window" _NET_WM_NAME 2>/dev/null | cut -d'"' -f2)" = "Virt Viewer" ] \
            && wmctrl -i -r "$window" -N "$vm (waiting) - Virt Viewer"
        [ -n "$window" ] && wmctrl -i -r "$window" -e "0,$(( left + index % columns * cell_width )),$(( top + index / columns * cell_height )),$cell_width,$(( cell_height - 32 ))" 2>/dev/null
        index=$(( index + 1 ))
    done
}

close_all() {
    local pid
    for pid in "${viewers[@]}"; do kill "$pid" 2>/dev/null; done
    exit 0
}
trap close_all TERM INT HUP

while true; do
    wmctrl -d >/dev/null 2>&1 || close_all  # the session is closed
    mapfile -t wanted < <(vms_running_first)
    if [ "${#wanted[@]}" -gt 0 ]; then
        for vm in "${!viewers[@]}"; do  # VMs no longer shown
            printf '%s\n' "${wanted[@]}" | grep -qx "$vm" && continue
            kill "${viewers[$vm]}" 2>/dev/null
            unset "viewers[$vm]"
        done
        for vm in "${wanted[@]}"; do  # viewers missing or closed
            if [ -z "${viewers[$vm]:-}" ] || ! kill -0 "${viewers[$vm]}" 2>/dev/null; then
                virt-viewer -c "$uri" --wait --reconnect "$vm" >/dev/null 2>&1 &
                viewers[$vm]=$!
            fi
        done
        sleep 2
        tile "${wanted[@]}"
    fi
    sleep 10
done
