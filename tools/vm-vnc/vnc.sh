#!/usr/bin/env bash
# VNC windows on the grinrip test VMs (libvirt session of the test host, SSH alias grinrip-test),
# used by the skills grinrip-vm-vnc-connect, -disconnect and -select-sessions (.claude/skills).
#   vnc.sh connect [VM…]     one window per running VM (or per VM named), reopened 10 s after a loss
#   vnc.sh disconnect [VM…]  closes the windows and tunnels of these VMs (all by default)
#   vnc.sh select-sessions   ticks, in a window, the running VMs to stay connected to
#   vnc.sh status            what runs
set -u

HOST=${GRINRIP_TEST_HOST:-grinrip-test}
VIRSH="virsh -c qemu:///session"
RETRY=10                       # seconds between two attempts
BASE_PORT=15900                # local ports: the first free from 15900
STATE=${XDG_RUNTIME_DIR:-/tmp}/grinrip-vm-vnc
HERE=$(cd "$(dirname "$0")" && pwd)
SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=10 -o ServerAliveInterval=5 -o ServerAliveCountMax=2 -o LogLevel=ERROR)

log() { echo "$(date +%T) [$1] $2" >>"$STATE/$1.log"; }

# "Disconnected" window, shown while the viewer is closed; the last attempt goes to its status file.
waiting=""
show_waiting() {
    local vm=$1
    echo "$(date +%T) : $2" >"$STATE/$vm.status"
    if [ -z "$waiting" ] || ! kill -0 "$waiting" 2>/dev/null; then
        python3 "$HERE/waiting.py" "$vm" "$RETRY" "$STATE/$vm.status" >>"$STATE/$vm.log" 2>&1 &
        waiting=$!
    fi
}
hide_waiting() {
    [ -n "$waiting" ] && kill "$waiting" 2>/dev/null
    waiting=""
}

# Loop of one VM: tunnel + viewer; when either ends, both stop and everything restarts after RETRY s.
supervise() {
    local vm=$1 local_port=$2
    trap 'kill $(jobs -p) 2>/dev/null; exit 0' TERM INT
    while true; do
        local display
        display=$(ssh "${SSH_OPTS[@]}" "$HOST" "$VIRSH vncdisplay $vm" 2>/dev/null | grep -o ':[0-9]*$')
        if [ -z "$display" ]; then
            log "$vm" "VM unreachable or shut off, retry in ${RETRY}s"
            show_waiting "$vm" "VM unreachable or switched off"
            sleep "$RETRY" & wait $!
            continue
        fi
        local remote_port=$((5900 + ${display#:}))
        log "$vm" "tunnel localhost:$local_port -> $HOST 127.0.0.1:$remote_port"
        ssh "${SSH_OPTS[@]}" -N -o ExitOnForwardFailure=yes \
            -L "$local_port:127.0.0.1:$remote_port" "$HOST" &
        local tunnel=$!
        # Wait for the local end of the tunnel (5 s at most)
        for _ in $(seq 50); do
            (exec 3<>"/dev/tcp/127.0.0.1/$local_port") 2>/dev/null && break
            kill -0 "$tunnel" 2>/dev/null || break
            sleep 0.1
        done
        vncviewer -AlertOnFatalError=0 -ReconnectOnError=0 -Shared=1 \
            "localhost::$local_port" >>"$STATE/$vm.log" 2>&1 &
        local viewer=$!
        # Hide the "disconnected" window once the viewer has held for 2 s
        sleep 2
        kill -0 "$viewer" 2>/dev/null && hide_waiting
        wait -n "$tunnel" "$viewer"
        kill "$tunnel" "$viewer" 2>/dev/null
        wait "$tunnel" "$viewer" 2>/dev/null
        log "$vm" "connection lost, reopened in ${RETRY}s"
        show_waiting "$vm" "connection lost"
        sleep "$RETRY" & wait $!
    done
}

connect() {
    mkdir -p "$STATE"
    if [ -z "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
        echo "No graphical session (DISPLAY empty)." >&2; exit 1
    fi
    local all vms
    all=$(ssh "${SSH_OPTS[@]}" "$HOST" "$VIRSH list --all --name") || {
        echo "Cannot list the VMs on $HOST." >&2; exit 1; }
    if [ $# -gt 0 ]; then
        vms="$*"
    else
        vms=$(ssh "${SSH_OPTS[@]}" "$HOST" "$VIRSH list --name")
        [ -n "$vms" ] || { echo "No VM running on $HOST (defined: $(echo $all))." >&2; exit 1; }
    fi
    local vm port
    for vm in $vms; do
        echo "$all" | grep -qx "$vm" || { echo "$vm: no such VM on $HOST" >&2; continue; }
        local pidfile="$STATE/$vm.pid"
        if [ -f "$pidfile" ] && kill -0 "$(cat "$pidfile")" 2>/dev/null; then
            echo "$vm: already open (localhost:$(cat "$STATE/$vm.port"))"
        else
            port=$(free_port)
            echo "$port" >"$STATE/$vm.port"
            setsid "$0" _supervise "$vm" "$port" </dev/null >/dev/null 2>&1 &
            echo $! >"$pidfile"
            echo "$vm: opening (localhost:$port, log $STATE/$vm.log)"
        fi
    done
}

# First local port from BASE_PORT that no supervised VM holds and nothing listens on.
free_port() {
    local port=$BASE_PORT pidfile taken
    while true; do
        taken=0
        for pidfile in "$STATE"/*.pid; do
            [ -f "$pidfile" ] && kill -0 "$(cat "$pidfile")" 2>/dev/null \
                && [ "$(cat "${pidfile%.pid}.port" 2>/dev/null)" = "$port" ] && taken=1
        done
        if [ "$taken" = 0 ] && ! (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then
            echo "$port"; return
        fi
        port=$((port + 1))
    done
}

# Closes the connections of the VMs named, or of all: each supervisor is killed with
# its process group (tunnel and viewer).
disconnect() {
    local pidfile found=0 pid vm
    for pidfile in "$STATE"/*.pid; do
        [ -f "$pidfile" ] || continue
        vm=$(basename "$pidfile" .pid)
        if [ $# -gt 0 ] && ! printf '%s\n' "$@" | grep -qx "$vm"; then continue; fi
        pid=$(cat "$pidfile")
        if kill -TERM -- "-$pid" 2>/dev/null; then echo "$vm: closed"; found=1; fi
        rm -f "$pidfile" "$STATE/$vm.port" "$STATE/$vm.status"
    done
    [ "$found" = 1 ] || echo "No connection closed."
}

# VMs whose connection is supervised.
supervised() {
    local pidfile
    for pidfile in "$STATE"/*.pid; do
        [ -f "$pidfile" ] && kill -0 "$(cat "$pidfile")" 2>/dev/null && basename "$pidfile" .pid
    done
}

# Window listing the running VMs (select.py), the connected ones ticked; on "Apply",
# connects the ones ticked and closes the others, killing their supervisor.
select_sessions() {
    local running connected chosen vm to_close=() to_open=()
    running=$(ssh "${SSH_OPTS[@]}" "$HOST" "$VIRSH list --name" | sed '/^$/d') || {
        echo "Cannot list the VMs on $HOST." >&2; exit 1; }
    connected=$(supervised)
    [ -n "$running$connected" ] || { echo "No VM running on $HOST, no connection open."; return; }
    chosen=$(python3 "$HERE/select.py" "$(echo $running)" "$(echo $connected)") || {
        echo "Selection cancelled: nothing changed."; return; }
    for vm in $connected; do
        echo "$chosen" | grep -qx "$vm" || to_close+=("$vm")
    done
    for vm in $chosen; do
        echo "$connected" | grep -qx "$vm" || to_open+=("$vm")
    done
    [ ${#to_close[@]} -gt 0 ] && disconnect "${to_close[@]}"
    [ ${#to_open[@]} -gt 0 ] && connect "${to_open[@]}"
    [ ${#to_close[@]} -eq 0 ] && [ ${#to_open[@]} -eq 0 ] && echo "No change."
    return 0
}

status() {
    local pidfile found=0
    for pidfile in "$STATE"/*.pid; do
        [ -f "$pidfile" ] || continue
        local vm; vm=$(basename "$pidfile" .pid)
        if kill -0 "$(cat "$pidfile")" 2>/dev/null; then
            echo "$vm: supervised — $(grep "\[$vm\]" "$STATE/$vm.log" | tail -n 1)"; found=1
        fi
    done
    [ "$found" = 1 ] || echo "No connection open."
}

case ${1:-} in
    connect) shift; connect "$@" ;;
    disconnect) shift; disconnect "$@" ;;
    select-sessions) select_sessions ;;
    status) status ;;
    _supervise) supervise "$2" "$3" ;;
    *) echo "Usage: $0 connect [VM…] | disconnect [VM…] | select-sessions | status" >&2; exit 2 ;;
esac
