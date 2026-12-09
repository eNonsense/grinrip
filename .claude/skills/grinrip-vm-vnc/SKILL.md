---
name: grinrip-vm-vnc
description: Opens, chooses or closes the VNC windows of the grinrip test VMs (libvirt session of the test host, SSH alias grinrip-test), reconnected automatically every 10 s when a connection is lost. Actions: connect, disconnect, select-sessions. Triggers: "connect to the test VMs", "disconnect the test VMs", "select the VM sessions"; in French: "ouvre les VM de test", "ferme les VNC des VM", "choisis les VM".
arguments: [action]
argument-hint: "[connect|disconnect|select-sessions]"
---

# VNC of the grinrip test VMs

The script `vnc.sh` (in the folder of this skill) does everything. Run it with the absolute path of this folder.

Action asked: `$action`. Run the section of that action. Without an action, take it from the user's words; if it is none of `connect`, `disconnect`, `select-sessions`, say so and list them.

## connect

```bash
<skill folder>/vnc.sh connect            # the running VMs
<skill folder>/vnc.sh connect <VM>…      # these ones, even switched off
```

- One TigerVNC window per VM running in `qemu:///session` on the test host (or per VM named), each through an SSH tunnel to `127.0.0.1` of the host, on the first free local port from `15900`.
- One supervisor per VM, detached from Claude Code (`setsid`): when the tunnel or the window closes (connection lost, VM restarted, window closed by hand), it starts them again 10 s later, then every 10 s while the connection fails (VM switched off, host unreachable). Meanwhile, a small window "<VM> — VNC disconnected" (`waiting.py`, GTK 3) stays on screen with the result of the last attempt and the countdown to the next one; it goes away as soon as the VNC window is open again. The VM is never started: never run `virsh start` unless the user asks for it (a test may be running).
- Running `connect` again does not duplicate a VM already supervised.
- Report with the output of the script, then `vnc.sh status` a few seconds later to say which windows are open and which VMs are switched off.

## disconnect

```bash
<skill folder>/vnc.sh disconnect          # every connection
<skill folder>/vnc.sh disconnect <VM>…    # these ones
```

Kills each supervisor with its process group (tunnel and window included). The VMs keep running.

## select-sessions

```bash
<skill folder>/vnc.sh select-sessions
```

A window (`select.py`, GTK 3) lists the running VMs, plus those still connected; the connected ones are ticked. On "Apply", the VMs ticked are connected, and the connection of each VM unticked is closed and its supervisor killed. "Cancel" changes nothing. The command waits for the user's answer: run it in the foreground, then report its output.

## Status and troubleshooting

- `vnc.sh status`: supervisors running and the last line of their log.
- Logs: `$XDG_RUNTIME_DIR/grinrip-vm-vnc/<VM>.log`.
- Needs a graphical session (`DISPLAY`) and `vncviewer` (TigerVNC). `GRINRIP_TEST_HOST` changes the SSH alias.
- Never write the name, address or account of the test host in the repository: only the alias `grinrip-test`.
