"""Commands in a test VM through its QEMU guest agent (tests/vms/host.sh), without network access to it.

Usage:
  python3 guest.py wait VM SECONDS              wait until the agent answers
  python3 guest.py run VM SECONDS COMMAND       run a shell command as root; its output, and its exit code
  python3 guest.py copy VM LOCAL REMOTE         copy a file into the VM

Uses `virsh qemu-agent-command` (libvirt session mode: LIBVIRT_DEFAULT_URI).
"""

import base64
import json
import subprocess
import sys
import time
from pathlib import Path

CHUNK = 48 * 1024  # bytes per write: the agent's messages are limited in size


def agent(vm: str, command: str, **arguments: object) -> dict:
    message = json.dumps({"execute": command, "arguments": arguments} if arguments else {"execute": command})
    result = subprocess.run(["virsh", "qemu-agent-command", vm, message], capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    return json.loads(result.stdout)["return"]


def wait(vm: str, seconds: float) -> int:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            agent(vm, "guest-ping")
            return 0
        except RuntimeError:
            time.sleep(3)
    print(f"no answer from the guest agent of {vm} after {seconds:g} s", file=sys.stderr)
    return 1


def run(vm: str, seconds: float, command: str) -> int:
    pid = agent(vm, "guest-exec", path="/bin/sh", arg=["-c", command], **{"capture-output": True})["pid"]
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        status = agent(vm, "guest-exec-status", pid=pid)
        if status["exited"]:
            for key, stream in (("out-data", sys.stdout), ("err-data", sys.stderr)):
                if key in status:
                    stream.write(base64.b64decode(status[key]).decode("utf-8", errors="replace"))
            return status.get("exitcode", 1)
        time.sleep(1)
    print(f"command still running after {seconds:g} s: {command}", file=sys.stderr)
    return 124


def copy(vm: str, local: Path, remote: str) -> int:
    handle = agent(vm, "guest-file-open", path=remote, mode="wb")
    try:
        data = local.read_bytes()
        for start in range(0, len(data), CHUNK):
            chunk = base64.b64encode(data[start:start + CHUNK]).decode()
            agent(vm, "guest-file-write", handle=handle, **{"buf-b64": chunk})
    finally:
        agent(vm, "guest-file-close", handle=handle)
    return 0


def main(args: list) -> int:
    """Written for the Python of the test host (3.8 on Ubuntu 20.04): no `match`."""
    if len(args) == 3 and args[0] == "wait":
        return wait(args[1], float(args[2]))
    if len(args) == 4 and args[0] == "run":
        return run(args[1], float(args[2]), args[3])
    if len(args) == 4 and args[0] == "copy":
        return copy(args[1], Path(args[2]), args[3])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
