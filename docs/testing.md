# Testing grinrip

How grinrip is tested, and how to set up the machines that run the tests. The test layers and their reasons are described in [package.md](package.md), section 4.

| Layer | Where | How |
|---|---|---|
| Unit tests | any PC with the sources | `python3 -m unittest discover -s tests -t .` |
| Containers, one per targeted distribution | the remote test host | `tests/containers/run.sh` (PLAN.md steps 27 and 29) |
| Desktop virtual machines | the remote test host (KVM) | `tests/vms/run.sh` (PLAN.md step 31) |
| Real DVDs | the PC with the DVD drive | complete rips (PLAN.md steps 13 and 30) |

## No secrets in this repository

The repository is public. It never contains the name, address or accounts of a machine on the local network, nor any key. The scripts only know the SSH alias **`grinrip-test`**; each client PC maps it to the real test host in its own `~/.ssh/config`, with its own key.

## Remote test host

The container tests run on a remote Linux PC, the *test host*, so that any PC can launch them: the development PCs (including a low-powered one), or the test host itself.

### Requirements

- Linux x86_64 with an SSH server (`openssh-server`), Docker with its rootless extras (`docker-ce-rootless-extras`), `uidmap`, `fuse-overlayfs` and `rsync`.
- About 10 GB of free disk in `/home` for the images (one per distribution, about 5 GB in all) and their build cache.
- The distribution of the test host does not matter: each container brings its own system and only shares the kernel.

### Test account

A dedicated account, `grinrip-test`, logs in with SSH keys only (password locked), has passwordless `sudo` (to install what the tests need) and its own rootless Docker, whose images live in its home folder. Its home directory holds only test files.

Created once, by an administrator of the test host; replace `<public key>` with the content of the first client's `~/.ssh/grinrip_test.pub` (see below):

```bash
# Account with a home directory, password locked (SSH key login only)
sudo useradd --create-home --shell /bin/bash grinrip-test

# Passwordless sudo, file syntax checked
echo 'grinrip-test ALL=(ALL) NOPASSWD:ALL' | sudo tee /etc/sudoers.d/grinrip-test >/dev/null
sudo chmod 440 /etc/sudoers.d/grinrip-test
sudo visudo -cf /etc/sudoers.d/grinrip-test

# Authorized keys: one line per client PC
sudo install -d -m 700 -o grinrip-test -g grinrip-test /home/grinrip-test/.ssh
echo '<public key>' | sudo tee /home/grinrip-test/.ssh/authorized_keys >/dev/null
sudo chown grinrip-test:grinrip-test /home/grinrip-test/.ssh/authorized_keys
sudo chmod 600 /home/grinrip-test/.ssh/authorized_keys

# The account's services (its rootless Docker) run without an open session
sudo loginctl enable-linger grinrip-test
sudo apt install uidmap fuse-overlayfs
```

Then, logged in as `grinrip-test` (`ssh grinrip-test` from a client), install its rootless Docker; the account must not be in the `docker` group, otherwise the setup tool refuses:

```bash
dockerd-rootless-setuptool.sh install
docker context show   # rootless
docker info --format '{{.DockerRootDir}}'   # /home/grinrip-test/.local/share/docker
```

If the SSH server restricts logins (`AllowUsers` or `AllowGroups` in `/etc/ssh/sshd_config` or `sshd_config.d/`), add `grinrip-test` there and reload it (`sudo systemctl reload ssh`).

Passwordless `sudo` gives root rights on the test host to every client that holds a key: hence one key per client, removable on its own, and an account that holds nothing else.

### Apart from the host's own Docker

The test host's system Docker may run other services, and its storage (usually in `/var`) may be small: the first builds of the four images once filled it. The tests therefore never use it: `host.sh` talks to the rootless Docker of the `grinrip-test` account (socket in `$XDG_RUNTIME_DIR`), which stores everything under `/home/grinrip-test` and sees none of the host's containers. In it:

- images named `grinrip-test/<distribution>` and labelled `grinrip`; containers started with `--rm`;
- after each run, the untagged former images and the build cache older than a week are removed.

## Client PCs

Each PC that launches the container tests has its own key and the `grinrip-test` alias.

1. Create the key, without passphrase (it only opens the test account):

   ```bash
   ssh-keygen -t ed25519 -N '' -C "grinrip-test@$(hostname)" -f ~/.ssh/grinrip_test
   ```

2. Add its public key (`~/.ssh/grinrip_test.pub`) as a new line of `/home/grinrip-test/.ssh/authorized_keys` on the test host.

3. Add the alias to `~/.ssh/config`, with the real name or address of the test host:

   ```
   Host grinrip-test
       HostName <test host>
       User grinrip-test
       IdentityFile ~/.ssh/grinrip_test
       IdentitiesOnly yes
   ```

4. Check, and record the host key on the first connection:

   ```bash
   ssh -o StrictHostKeyChecking=accept-new grinrip-test 'sudo -n true && docker info --format "{{.DockerRootDir}}"'
   ```

On the test host itself, run the tests from the `grinrip-test` account with `GRINRIP_TEST_HOST=local`, or give the alias `HostName localhost`.

## Running the container tests

```bash
tests/containers/run.sh                     # both phases, the four distributions
tests/containers/run.sh --sources           # tests from the sources only (fast)
tests/containers/run.sh --package debian-13 # Debian package only, some distributions
```

Distribution names: `tests/containers/distributions`. Images (targets of `tests/containers/Containerfile`): `sources` and `clean` for each distribution, and `build` for Debian 13 only. Two phases for each distribution:

- **sources** (image `sources`, with grinrip's dependencies): the unit tests (the GTK ones on a virtual display, `xvfb-run`), then `grinrip.py check`, from the sources (`in_container.sh sources`).
- **package**:
  1. once for all the distributions, in the `build` image of Debian 13, `dpkg-buildpackage` builds `grinrip_<version>_all.deb`, then `lintian` checks it and fails on an error (`package_build.sh`). One package for all, as published: built on Debian, it is compressed with xz, which every dpkg reads (Ubuntu's `dpkg-deb` uses zstd); Debian's lintian is also the strictest (Ubuntu's rejects the `unstable` distribution of the changelog). Building on Ubuntu 26.04 also fails on the test host: its `tar` calls a function that the test host's older kernel lacks;
  2. in the `clean` image, the bare distribution (with the translations, which the Ubuntu and Mint images leave out), `apt install ./grinrip_*.deb` installs it and resolves its dependencies and recommendations, as on a real system; the user service must be enabled for every user; then the test tools are installed, and the unit tests and `grinrip check` run on the installed code (`GRINRIP_CODE=/usr/share/grinrip`, `package_install.sh`). The packages apt downloads are kept from one run to the next in a volume per distribution (`grinrip-apt-<distribution>`).

In both phases, `check` may only miss libdvdcss: `libdvd-pkg` does not build it without being asked.

How it runs:

- The working tree, uncommitted changes included, is copied with `rsync` to `~/src/<client host name>/` on the test host: each client has its own folder, so two clients can run the tests at the same time; the images are shared.
- The images are built and the tests run there through `ssh grinrip-test`. The client only needs `ssh` and `rsync`.
- The images are built in the background, two at a time (`GRINRIP_TEST_BUILDS` changes it), distribution after distribution (`images.sh`); the phases of a distribution start as soon as its images are ready, one distribution after the other; a summary ends the output.
- The apt packages of the `sources` images are read from `src/grinrip/system/deps.py`: a dependency added there is installed in every image, and a package name missing from a distribution makes its build fail. `tests/test_package.py` checks that `debian/control` declares them too.
- The first build of the nine images takes about 45 minutes (downloads); later runs reuse the cache: about fifteen seconds for `--sources`, about eleven minutes for both phases (apt installs and configures the package and its hundreds of dependencies in each bare distribution; the downloads come from the cache). The images are rebuilt when `deps.py` or the `Containerfile` change, and when a distribution publishes a new base image. A `404 Not Found` from the Ubuntu security mirror means it is syncing: the build tries twice more, two minutes apart, otherwise run it again later.
- `GRINRIP_TEST_HOST` names another SSH host; `GRINRIP_TEST_HOST=local` runs on this machine (on the test host itself, from the `grinrip-test` account).

## Running the desktop VM tests

One virtual machine per supported distribution and desktop (`tests/vms/machines`), on the test host, with KVM. Each one is installed without any click, kept in a snapshot `clean`, and reverted to it before each test: the package is always tested on a fresh system, like a new user's.

```bash
tests/vms/run.sh list                      # the VMs and their state
tests/vms/run.sh install debian-13-kde     # unattended installation, then snapshot "clean"
tests/vms/run.sh dvd                       # the test DVD image (once)
tests/vms/run.sh package                   # the package to test (container tests of Debian 13)
tests/vms/run.sh test debian-13-kde        # the package in the VM, with the test DVD
tests/vms/run.sh test mint-22.3-xfce mint-22.3-mate   # several VMs: as many at a time as the host can run
tests/vms/run.sh desktop debian-13-kde     # snapshot "desktop", with the memory and grinrip's dependencies: tests without booting
tests/vms/run.sh complete debian-13-kde    # snapshot "desktop" taken again with the dependencies of the latest package
GRINRIP_VM_FROM=clean tests/vms/run.sh test debian-13-kde   # from the system as installed: dependencies from the mirrors
tests/vms/run.sh front debian-13-gnome   # the question while the user types elsewhere
tests/vms/run.sh always mint-22.3-mate     # "Always do this" with Rip with grinrip: one rip, by the desktop
tests/vms/run.sh customize debian-13-kde --run-command '...'   # change the fresh system (virt-customize)
tests/vms/run.sh remove debian-13-kde
```

### On the test host

- Packages, installed once without their recommendations (no system libvirt daemon, no bridged network): `sudo apt-get install --no-install-recommends qemu-kvm qemu-utils libvirt-daemon libvirt-clients virtinst xorriso libguestfs-tools smartmontools`, then `sudo usermod -aG kvm grinrip-test` (log in again). `virt-customize` (libguestfs-tools) boots the host's kernel, which Ubuntu keeps readable by root only: `sudo dpkg-statoverride --update --add root root 0644 /boot/vmlinuz-$(uname -r)` (again after a new kernel).
- The VMs run in libvirt's session mode (`qemu:///session`): they belong to the test account, use the user-mode network (outgoing only) and show their screen over VNC on `127.0.0.1` only.
- Disk: about 10 GB per installed VM (25 GB at most), plus the installer images (1 to 6 GB each). They go to `~/grinrip-vms` (`GRINRIP_VMS` changes it), which can be a link to another folder. Put the VM disks on an SSD: a desktop VM reaches its desktop about three times sooner than from a hard disk (27 s against 73 s from the snapshot `clean`, measured on the test host). The installer images are only read during installations: `~/grinrip-vms/isos` can be a link to a slower disk. On btrfs, create the folder of the VM disks with `chattr +C` (no copy-on-write).
- Heat: a long write can overheat the SSD of a small test host (a mini-PC) until the whole host freezes; it was seen during a 50 GB copy. The VMs therefore write to their disk at 40 MB/s at most (`GRINRIP_VM_WRITE_MB_S`, 0 for no limit): set at installation and again before each test, since `snapshot-revert` brings back the definition saved in the snapshot. `run.sh status` shows the temperature of the drive of the VMs when `smartctl` can read it (package `smartmontools`, through `sudo` without password); above 75 °C, wait before an installation. Copy large files to that drive slowly (`ionice -c3`, `rsync --bwlimit`).
- Memory: 4 GB per running VM; the tests run one VM at a time.

### Installation

`install.sh` boots the installer of the image directly on its kernel (`virt-install --location`), with the answers of `tests/vms/unattended/`: a preseed for Debian (injected into the initrd), autoinstall for Ubuntu and a ubiquity preseed for Linux Mint (served over HTTP to the live installer). The images and their SHA-256 come from the official sites (`iso.sh`); the newest point release is taken. The systems are installed in French, with the account `tester` (password `grinrip`: a disposable VM reachable only from the test host), logged in automatically, and the QEMU guest agent, through which the tests drive the VM without network access to it (`guest.py`). Mint's installer reads the preseed but ignores `ubiquity/success_command`: the guest agent is added afterwards to the disk of the VM switched off, with `virt-customize`, which also turns off Mint's welcome screen (`finish_mint`, before the snapshot). LMDE has no unattended installation (family `manual` in `machines`): `run.sh install lmde-7-cinnamon` creates the VM and boots it on the installer, put in the first CD drive (the only one the BIOS boots from). Install it by hand from its window (VNC, or the wall below), with the same choices as the other VMs:

- language French (France), time zone Europe/Paris, keyboard French (standard AZERTY);
- full name `Tester`, user name `tester`, computer name `grinrip-vm`, password `grinrip`; automatic login ticked, home folder not encrypted;
- automatic partitioning on the whole disk, without LVM or encryption; GRUB on `/dev/vda`; no multimedia codecs (a base system, as on Mint);
- no update after the installation, so that the VM stays comparable to the others.

At the end, switch the VM off rather than restart it (it would boot on the installer again), then `tests/vms/run.sh finish lmde-7-cinnamon` empties the CD drive, adds the guest agent the same way as on Mint and takes the snapshot `clean`.

### Test

`scenario.sh`: back to the fresh system and the desktop opened by automatic login, from the snapshot `desktop` if there is one (`run.sh desktop`: taken with the memory after a second login, the dependencies and recommendations of grinrip installed (`apt-get satisfy`), so the VM is at its desktop a few seconds after the revert and installing grinrip downloads nothing (`run.sh complete` adds them to an existing snapshot; `GRINRIP_VM_FROM=clean` starts from the system as installed instead), its clock set again with `date` through the guest agent; the memory is saved in the disk of the VM, 2 to 4 GB, one VM at a time and the drive cool first), otherwise from `clean`, booted; the package copied into the VM and installed by `apt` (its dependencies come from the distribution's mirrors); the test DVD inserted into the virtual drive (`virsh change-media`), as a user would; then grinrip alone, without any answer: preparation window, rip question, encoding after the countdown (10 s in the test VMs, `QUESTION_SECONDS`, instead of 30 s), ejection, films folder; the test fails if the DVD is ripped a second time within the 15 s after the film (a remount after a failed ejection). Screenshots along the way go to `~/grinrip-vms/shots/<VM>/` (PNG images, `scp` them to look at them), and the output ends with the films, the state of the drive and the grinrip log. The output is also kept in `~/grinrip-vms/logs/test-<VM>.log`. The VM is then switched off (each running VM takes 4 GB of memory); started again, it shows the state of the end of its test, films included; the next test starts again from the snapshot `clean`. Several VMs are tested at a time, as many as the host can run: its memory less 4 GB left to the host, and its processors, divided by those of a VM (4 GB, 2 processors), as `run.sh status` shows; 2 on a host with 16 GB and 4 processors. Each one starts 30 s after the previous; the logs are then shown at the end, VM by VM. `GRINRIP_VM_PARALLEL=N` sets another number (1: one after the other). Each VM writes to the disk too: watch its temperature with `run.sh status`.

The test DVD (`make_test_dvd.sh`, built in a Debian container): a 2-minute test pattern, PAL 16:9, English then French audio, French then English subtitles, volume name `BIG_BUCK_BUNNY` (TMDb finds the open film of the Blender Foundation, original language English). No copyrighted content, no protection.

To watch a VM: `ssh -L 5900:127.0.0.1:5900 grinrip-test`, then a VNC viewer on `localhost:5900` (`virsh vncdisplay <VM>` gives the display: `:1` is port 5901).

To look at a VM and act in it from a client, without a viewer (used by Claude Code to check the checklist itself):

```bash
tests/vms/run.sh shot debian-13-kde                 # PNG copied to ~/.cache/grinrip-vms/ (GRINRIP_VM_SHOTS), path and screen size printed
tests/vms/run.sh click debian-13-kde 540 380        # X Y in pixels of the screenshot; [left|right|middle] [double]
tests/vms/run.sh scroll debian-13-kde 540 380 down 3
tests/vms/run.sh key debian-13-kde ctrl-alt-t ret   # QEMU key codes (qcodes), pressed together within a combination
tests/vms/run.sh type debian-13-kde "Big Buck Bunny"  # on the French AZERTY keyboard of the VMs (azerty.py)
```

`screen.py` takes the screenshot (`virsh screenshot`: PNG with libvirt 10, PPM before, then converted to PNG with the standard library); `control.py` drives the VM's USB tablet and keyboard through QEMU's monitor (`virsh qemu-monitor-command`, `input-send-event` and `send-key`). These commands copy the working tree only when the VM scripts changed. These modules start with `from __future__ import annotations`, so that they also run with the Python 3.8 of older test hosts.

To watch the VMs on the test host's own screen: `wall.sh`, run in the graphical session of an account of the test host other than the test account, tiles one `virt-viewer` window per VM, as many as the host can run at a time (the same count as the tests: 2 side by side on a host with 16 GB and 4 processors; `GRINRIP_WALL_TILES` sets another number): the running VMs first, then the others, which wait for their VM to start; a closed viewer is reopened 10 s later. That account reaches the libvirt session of the test account over SSH to `localhost`, with a key of its own allowed from the test host only. Set up once (as an administrator of the test host; `<account>` is that account):

```bash
sudo apt-get install --no-install-recommends virt-viewer wmctrl
sudo -u <account> ssh-keygen -t ed25519 -N '' -f /home/<account>/.ssh/grinrip_vms
# its public key, allowed from the test host only
echo "from=\"127.0.0.1,::1\" $(sudo cat /home/<account>/.ssh/grinrip_vms.pub)" | sudo tee -a /home/grinrip-test/.ssh/authorized_keys
# the alias grinrip-vms in its ~/.ssh/config (block at the top of wall.sh): virt-viewer reads the key only from there
sudo -u <account> install -D -m 755 tests/vms/wall.sh /home/<account>/.local/bin/grinrip-vm-wall
```

then a launcher or an autostart entry (`~/.config/autostart/grinrip-vm-wall.desktop`) running `~/.local/bin/grinrip-vm-wall` in that account's session. If the screen is normally used by another account, switch to that one without closing it: `dm-tool switch-to-user <account>` (LightDM), or "Switch user" in the menu.

The checklist of step 31 is filled in by hand from the screenshots and the log, and by looking at the VM for what they cannot show (configuration editor).
