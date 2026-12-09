---
name: grinrip-vm-vnc-select-sessions
description: Shows a window listing the running grinrip test VMs, to tick the ones to stay connected to by VNC; on Apply, the VMs unticked are disconnected (supervisor killed) and the ones ticked connected. Triggers: "select the VM sessions", "choose the VMs to watch"; in French: "choisis les VM", "sélectionne les sessions des VM".
---

# Choose the grinrip test VMs to stay connected to

Run, from the repository root, in the foreground (the command waits for the user's answer):

```bash
tools/vm-vnc/vnc.sh select-sessions
```

- A window (`select.py`, GTK 3) lists the VMs running on the test host, plus those still connected; the connected ones are ticked.
- "Apply": each VM ticked is connected (as grinrip-vm-vnc-connect does), and the connection of each VM unticked is closed and its supervisor killed. "Cancel", or closing the window: nothing changes.
- The VMs are never started nor stopped.

Report with the output of the script, then `tools/vm-vnc/vnc.sh status`.
