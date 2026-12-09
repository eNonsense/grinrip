"""Tests of the reading of the hosts of ~/.ssh/config (ssh_hosts.py)."""

import tempfile
import unittest
from pathlib import Path

from grinrip.delivery.ssh_hosts import ssh_hosts
from tests import FIXTURES


class SshHostsTest(unittest.TestCase):
    def test_exact_names_includes_first_without_duplicates(self) -> None:
        # The Include line comes first; patterns, "Host *" and "!" are discarded.
        self.assertEqual(ssh_hosts(FIXTURES / "ssh" / "config"),
                         ["media-box", "nas", "myserver", "nas-backup", "quoted", "with space"])

    def test_missing_file(self) -> None:
        self.assertEqual(ssh_hosts(FIXTURES / "ssh" / "absent"), [])

    def test_include_loop_stops(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config"
            config.write_text("Host loop\nInclude config\n", encoding="utf-8")
            self.assertEqual(ssh_hosts(config), ["loop"])


if __name__ == "__main__":
    unittest.main()
