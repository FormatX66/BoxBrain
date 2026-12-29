"""Regression for the independent network-mode and console runtime paths."""
import re
import shlex
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_sources():
    return (
        (ROOT / "scripts/boxbrain-network-mode.sh").read_text(),
        (ROOT / "src/boxbrain/standalone_discovery.py").read_text(),
        (ROOT / "systemd/boxbrain.service").read_text(),
    )


def observe_install(script):
    # Execute the real write_mode function, but mock install and sed.
    # The mock returns an already-current state to avoid any state-file writes.
    assignments = "\n".join(re.findall(r"^state_(?:dir|file)=.*$", script, re.M))
    function = re.search(r"^write_mode\(\) \{\n.*?^\}", script, re.M | re.S).group()
    harness = '''
install() { printf '%s\\n' "INSTALL $*"; }
sed() { printf '%s\\n' target; }
logger() { :; }
'''
    result = subprocess.run(
        ["/bin/sh", "-eu", "-c",
         assignments + "\n" + harness + "\n" + function + "\nwrite_mode target"],
        check=True, capture_output=True, text=True,
    )
    lines = result.stdout.splitlines()
    assert lines[-1] == "target"
    return shlex.split(lines[0])[1:]


class NetworkModeRuntimeTest(unittest.TestCase):
    def setUp(self):
        self.script, self.discovery, self.service = load_sources()

    def test_network_writer_never_reowns_console_directory(self):
        args = observe_install(self.script)
        self.assertEqual(args, [
            "-d", "-o", "root", "-g", "root", "-m", "0755",
            "/run/boxbrain-network-mode",
        ])
        runtime = re.search(r"^RuntimeDirectory=(.*)$", self.service, re.M).group(1)
        console_dir = "/run/" + runtime
        self.assertNotEqual(args[-1], console_dir)

    def test_restart_contract_preserves_mode_file(self):
        # Model systemd removal of its RuntimeDirectory on service stop.
        # This is an isolated lifecycle fixture, not a live systemd test.
        args = observe_install(self.script)
        netdir = args[-1]
        runtime = re.search(r"^RuntimeDirectory=(.*)$", self.service, re.M).group(1)
        console_dir = "/run/" + runtime
        files = {console_dir + "/control.sock", netdir + "/network-mode"}
        files = {p for p in files if not p.startswith(console_dir + "/")}
        self.assertIn(netdir + "/network-mode", files)
        self.assertNotIn(console_dir + "/control.sock", files)

    def test_writer_reader_exact_path_alignment(self):
        netdir = observe_install(self.script)[-1]
        self.assertIn('state_file="$state_dir/network-mode"', self.script)
        path = re.search(r'MODE_FILE = Path\(os.environ.get\("BOXBRAIN_NETWORK_MODE_FILE", "([^"]+)"\)\)', self.discovery).group(1)
        self.assertEqual(path, netdir + "/network-mode")


if __name__ == "__main__":
    unittest.main()
