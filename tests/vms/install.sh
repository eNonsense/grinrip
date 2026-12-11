# Sourced by host.sh: unattended installation of a test VM, then its "clean" snapshot.
#
# The installer boots directly on the kernel of the image (virt-install
# --location), with the answers of tests/vms/unattended: injected into the
# initrd for Debian, served over HTTP to the live installers of Ubuntu and
# Mint (the host is 10.0.2.2 from the VM, user-mode network). The installation
# ends by switching the VM off; the snapshot "clean" then keeps the fresh system.

# Disk cache "unsafe": the guest's flushes are ignored, much faster on a hard
# disk; a crash of the host can only cost a disposable VM.
MEMORY_MB=4096
CPUS=2
DISK_GB=25
HOST_RESERVE_MB=4096  # left to the host: its system, its desktop, its other services

# How many VMs the host can run at a time: its memory (less HOST_RESERVE_MB) and its
# processors, divided by those of a VM; at least 1. Read through libvirt, as wall.sh
# does (same rule there): it also gives the right answer for a remote host.
vm_capacity() {
    LC_ALL=C virsh nodeinfo | awk -v vm_mb="$MEMORY_MB" -v vm_cpus="$CPUS" -v reserve="$HOST_RESERVE_MB" '
        /^CPU\(s\):/ {cpus = $2} /^Memory size:/ {mb = int($3 / 1024)}
        END {n = int((mb - reserve) / vm_mb); c = int(cpus / vm_cpus); if (c < n) n = c; if (n < 1) n = 1; print n}'
}

# Writes of a VM to its disk, at most (MB/s; 0: no limit). An installation writes
# about 10 GB at once: unbridled, it can overheat the SSD of a small test host
# until the whole host freezes (docs/testing.md).
WRITE_MB_S="${GRINRIP_VM_WRITE_MB_S:-40}"

# The limit of the VM $1's disk writes, kept in its definition (also after
# snapshot-revert, which brings back the definition saved in the snapshot).
limit_disk_writes() {
    local target
    [ "$WRITE_MB_S" -gt 0 ] || return 0
    target="$(virsh domblklist "$1" --details | awk '$2 == "disk" {print $3; exit}')"
    [ -n "$target" ] || return 0
    virsh blkdeviotune "$1" "$target" --write-bytes-sec $(( WRITE_MB_S * 1024 * 1024 )) --config \
        $([ "$(virsh domstate "$1" 2>/dev/null)" = running ] && echo --live) >/dev/null
}

# Serves the folder $1 on 127.0.0.1 (seen as 10.0.2.2 by the VM); sets $http_pid and $http_port.
serve_answers() {
    http_port=$(( 18000 + RANDOM % 1000 ))
    mkdir -p "$vms/logs"
    # The requests show whether the installer did fetch its answers (-u: written as they come,
    # not lost in a buffer when the server is stopped).
    python3 -u -m http.server --bind 127.0.0.1 --directory "$1" "$http_port" >"$vms/logs/$name-answers.log" 2>&1 &
    http_pid=$!
}

# Options of virt-install for the family of the current VM, in the array install_args.
install_options() {
    local iso="$1" answers="$2"
    case "$family" in
        debian)
            sed "s/@DESKTOP@/$desktop/" "$here/unattended/debian.preseed" > "$answers/preseed.cfg"
            install_args=(--location "$iso" --initrd-inject "$answers/preseed.cfg"
                          --initrd-inject "$here/unattended/debian-late.sh" --os-variant debian10
                          --extra-args "auto=true priority=critical locale=fr_FR.UTF-8 keyboard-configuration/xkb-keymap=fr")
            ;;
        ubuntu)
            sed "s|@PASSWORD_HASH@|$(openssl passwd -6 -salt grinripvm grinrip)|" "$here/unattended/ubuntu.yaml" \
                > "$answers/user-data"
            : > "$answers/meta-data"
            serve_answers "$answers"
            install_args=(--location "$iso,kernel=casper/vmlinuz,initrd=casper/initrd" --os-variant ubuntu20.04
                          --disk "path=$iso,device=cdrom,bus=sata,readonly=on"
                          --extra-args "autoinstall ds=nocloud-net;s=http://10.0.2.2:$http_port/ ---")
            ;;
        mint)
            serve_answers "$answers"
            cp "$here/unattended/mint.preseed" "$answers/"
            install_args=(--location "$iso,kernel=casper/vmlinuz,initrd=casper/initrd.lz" --os-variant ubuntu20.04
                          --disk "path=$iso,device=cdrom,bus=sata,readonly=on"
                          --extra-args "boot=casper automatic-ubiquity noprompt url=http://10.0.2.2:$http_port/mint.preseed locale=fr_FR keyboard-configuration/layoutcode=fr ---")
            ;;
        manual)  # the installer in the first drive: the only one the BIOS boots from
            first_drive="path=$iso,device=cdrom,bus=sata,readonly=on"
            install_args=(--os-variant debian10 --boot cdrom,hd)
            ;;
        *) echo "unknown family: $family" >&2; return 1 ;;
    esac
}

install_vm() {
    local name="$1" iso answers status first_drive="device=cdrom,bus=sata"
    read_machine "$name" || return 1
    if virsh dominfo "$name" >/dev/null 2>&1; then
        echo "$name already exists (remove it first: host.sh remove $name)" >&2
        return 1
    fi
    iso="$(fetch_iso)" || return 1
    answers="$(mktemp -d)"
    http_pid=""
    install_options "$iso" "$answers" || return 1
    mkdir -p "$vms/disks"
    # Created here rather than by virt-install: libvirt refuses a second disk in the
    # same folder while it is still allocating another one (two installations at once).
    qemu-img create -q -f qcow2 "$vms/disks/$name.qcow2" "${DISK_GB}G" || return 1
    echo "--- installation of $name (VNC on 127.0.0.1, see: virsh vncdisplay $name)"
    virt-install --name "$name" --memory "$MEMORY_MB" --vcpus "$CPUS" --cpu host-passthrough \
        --disk "path=$vms/disks/$name.qcow2,format=qcow2,bus=virtio,cache=unsafe,discard=unmap$(write_limit_option)" \
        --disk "$first_drive" \
        --network user,model=virtio --graphics vnc,listen=127.0.0.1 --video virtio \
        --channel unix,target_type=virtio,name=org.qemu.guest_agent.0 \
        "${install_args[@]}" --noautoconsole $([ "$family" = manual ] || echo "--wait -1 --noreboot")
    status=$?
    if [ "$family" = manual ] && [ "$status" -eq 0 ]; then
        echo "$name started on its installer: install it by hand (docs/testing.md), switch it off, then: host.sh finish $name"
        return 0
    fi
    [ -n "$http_pid" ] && kill "$http_pid" 2>/dev/null
    rm -rf "$answers"
    [ "$status" -eq 0 ] || { echo "installation of $name failed (code $status)" >&2; return 1; }
    eject_installer "$name"
    [ "$family" = mint ] && { finish_mint "$name" || return 1; }
    virsh snapshot-create-as "$name" clean "fresh installation" >/dev/null && echo "$name installed, snapshot \"clean\""
}

# The write limit, as an option of virt-install --disk (the VM is created running).
write_limit_option() {
    [ "$WRITE_MB_S" -gt 0 ] && echo ",iotune.write_bytes_sec=$(( WRITE_MB_S * 1024 * 1024 ))"
}

# End of a Mint installation, on the disk of the VM switched off (virt-customize,
# package libguestfs-tools): Mint's ubiquity ignores ubiquity/success_command.
# - QEMU guest agent: the tests drive the VM through it (guest.py);
# - no welcome screen, which would hide the windows in the screenshots;
# - no wait in the boot menu (LMDE waits 5 s, Mint does not).
# Also usable after an installation by hand (LMDE): host.sh finish VM.
finish_mint() {
    echo "--- guest agent and setup added to the disk of $1"
    virt-customize -q -a "$vms/disks/$1.qcow2" --install qemu-guest-agent,spice-vdagent \
        --mkdir /home/tester/.linuxmint/mintwelcome --touch /home/tester/.linuxmint/mintwelcome/norun.flag \
        --run-command "chown -R tester:tester /home/tester/.linuxmint" \
        --run-command "sed -i 's/^GRUB_TIMEOUT=.*/GRUB_TIMEOUT=0/' /etc/default/grub && update-grub"
}

# Removes the installer image from the VM, keeping the test drive (the first CD
# drive) empty: the second drive of the live installers is removed, the first
# one emptied (installation by hand).
eject_installer() {
    local target first
    first="$(virsh domblklist "$1" --details | awk '$2 == "cdrom" {print $3; exit}')"
    for target in $(virsh domblklist "$1" --details | awk '$2 == "cdrom" && $4 ~ /\.iso$/ {print $3}'); do
        if [ "$target" = "$first" ]; then virsh change-media "$1" "$target" --eject --config >/dev/null
        else virsh detach-disk "$1" "$target" --config >/dev/null; fi
    done
}
