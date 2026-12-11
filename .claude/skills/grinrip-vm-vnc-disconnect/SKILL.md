---
name: grinrip-vm-vnc-disconnect
description: Closes the VNC windows of the grinrip test VMs opened by grinrip-vm-vnc-connect, with their tunnels and supervisors; the VMs keep running. Triggers: "disconnect the test VMs", "close the VNC of the VMs"; in French: "ferme les VNC des VM", "déconnecte les VM".
argument-hint: "[VM…]"
---

# Disconnect from the grinrip test VMs

Run, from the repository root:

```bash
tools/vm-vnc/vnc.sh disconnect $ARGUMENTS   # no VM named: every connection; VMs named: these ones
```

Each supervisor is killed with its process group (tunnel and window included). The VMs keep running. Report with the output of the script, then `tools/vm-vnc/vnc.sh status`.
