# Testing grinrip

How grinrip is tested, and how to set up the machines that run the tests. The test layers and their reasons are described in [package.md](package.md), section 4.

| Layer | Where | How |
|---|---|---|
| Unit tests | any PC with the sources | `python3 -m unittest discover -s tests -t .` |
| Containers, one per targeted distribution | the remote test host | `tests/containers/run.sh` (PLAN.md steps 27 and 29) |
| Desktop virtual machines | a Linux PC with KVM | PLAN.md step 31 |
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
tests/containers/run.sh                 # the four distributions
tests/containers/run.sh debian-13       # some of them (names in tests/containers/distributions)
```

- The working tree, uncommitted changes included, is copied with `rsync` to `~/src/<client host name>/` on the test host: each client has its own folder, so two clients can run the tests at the same time; the images are shared.
- The images are built and the tests run there through `ssh grinrip-test`. The client only needs `ssh` and `rsync`.
- The images are built two at a time (`GRINRIP_TEST_BUILDS` changes it), then the tests run in each, one after the other; a summary ends the output.
- In each container: the unit tests (the GTK ones on a virtual display, `xvfb-run`), then `grinrip.py check`, where only libdvdcss may be missing (`libdvd-pkg` is not installed in the images).
- The apt packages of the images are read from `src/grinrip/system/deps.py`: a dependency added there is installed in every image, and a package name missing from a distribution makes its build fail.
- The first build of the four images takes about half an hour (downloads); later runs reuse the cache and take about fifteen seconds. A `404 Not Found` from the Ubuntu security mirror means it is syncing: the build tries twice more, two minutes apart, otherwise run it again later.
- `GRINRIP_TEST_HOST` names another SSH host; `GRINRIP_TEST_HOST=local` runs on this machine (on the test host itself, from the `grinrip-test` account).
