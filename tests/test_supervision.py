"""Regression checks for the real CLI and Manager in a temporary runtime."""

import json
import os
import shlex
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import psutil
import yaml


class SupervisionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="automonitor-test-")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.config = self.root / "config"
        self.apps = self.root / "apps"
        self.config.mkdir()
        self.apps.mkdir()
        self.socket = self.config / ".manager.sock"
        self.catalog = self.config / "apps.yaml"
        self.env = {**os.environ, "AUTOMONITOR_HOME": str(self.root)}

    def write_catalog(self, *programs):
        tmp = self.catalog.with_suffix(".tmp")
        tmp.write_text(yaml.safe_dump({"programs": list(programs)}))
        tmp.replace(self.catalog)

    def program(self, name, script="import time; time.sleep(90)", **fields):
        return {
            "name": name,
            "cmd": shlex.join([sys.executable, "-c", script]),
            "enabled": True,
            "restart_delay": 20,
            **fields,
        }

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "automonitor.monitor", *args], env=self.env,
            text=True, capture_output=True, timeout=25,
        )

    def request(self, action, name=None, operation=None, timeout=1):
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(timeout)
            client.connect(str(self.socket))
            request = {"action": action, "name": name, "id": operation}
            client.sendall(json.dumps(request).encode() + b"\n")
            with client.makefile("rb") as stream:
                return json.loads(stream.readline())

    def snapshot(self):
        return {row["name"]: row["status"] for row in self.request("status")["status"]["programs"]}

    def wait_for(self, check, timeout=8):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                result = check()
                if result:
                    return result
            except (OSError, KeyError):
                pass
            time.sleep(0.05)
        self.fail("No se cumplió la condición esperada")

    def start_manager(self):
        process = subprocess.Popen(
            [sys.executable, "-m", "automonitor.manager"],
            env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

        def stop():
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
                    self.fail("El Manager no terminó de forma ordenada")

        self.addCleanup(stop)
        self.wait_for(self.socket.is_socket)
        return process

    def test_cli_exits_and_catalog_validation(self):
        self.write_catalog(self.program("alpha"))
        self.assertEqual(self.cli("list").returncode, 0)
        self.assertEqual(self.cli("validate").returncode, 0)
        self.assertEqual(self.cli("restart", "alpha").returncode, 1)
        self.assertEqual(self.cli("restart").returncode, 2)
        self.write_catalog(self.program("alpha"), self.program("alpha"))
        result = self.cli("validate")
        self.assertEqual(result.returncode, 1)
        self.assertIn("duplicado", result.stdout)

    def test_reload_keeps_last_valid_catalog_and_controls_workers(self):
        first, second = self.program("alpha"), self.program("beta")
        self.write_catalog(first, second)
        self.start_manager()
        self.wait_for(lambda: all(row["pid"] for row in self.snapshot().values()) and
                      len(self.snapshot()) == 2)
        pid = self.snapshot()["alpha"]["pid"]
        self.catalog.write_text("programs: [")
        self.wait_for(lambda: self.request("status")["status"]["config_error"])
        self.assertEqual(self.snapshot()["alpha"]["pid"], pid)
        self.assertEqual(self.cli("disable", "alpha").returncode, 1)
        self.write_catalog(first, self.program("delta"))
        self.wait_for(lambda: set(self.snapshot()) == {"alpha", "delta"})
        self.assertEqual(self.snapshot()["alpha"]["pid"], pid)
        self.assertEqual(self.cli("disable", "alpha").returncode, 0)
        self.assertFalse(self.snapshot()["alpha"]["running"])
        self.assertEqual(self.cli("enable", "alpha").returncode, 0)
        self.assertNotEqual(self.snapshot()["alpha"]["pid"], pid)
        self.assertEqual(self.cli("kill", "alpha").returncode, 0)
        self.assertEqual(self.snapshot()["alpha"]["phase"], "retrying")

    def test_repeated_failures_enter_backoff(self):
        self.write_catalog(self.program("failure", "raise SystemExit(9)", restart_delay=0))
        self.start_manager()
        self.wait_for(lambda: self.snapshot()["failure"]["last_exit_code"] == 9)
        # The initial retries use the short polling interval. Once the process
        # stays in retrying for over a second, the longer backoff is active.
        deadline = time.monotonic() + 8
        paused_since = None
        while time.monotonic() < deadline:
            if self.snapshot()["failure"]["phase"] == "retrying":
                paused_since = paused_since or time.monotonic()
                if time.monotonic() - paused_since > 1:
                    return
            else:
                paused_since = None
            time.sleep(0.05)
        self.fail("No se observó la pausa extendida")

    def test_status_remains_available_during_restart_and_group_is_cleaned(self):
        script = """
import signal, subprocess, sys, time
from pathlib import Path
signal.signal(signal.SIGTERM, signal.SIG_IGN)
child = subprocess.Popen([sys.executable, "-c",
    "import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); time.sleep(90)"])
Path("child.pid").write_text(str(child.pid))
time.sleep(90)
"""
        self.write_catalog(self.program("alpha", script))
        self.start_manager()
        marker = self.apps / "child.pid"
        self.wait_for(lambda: marker.is_file() and marker.stat().st_size)
        child = psutil.Process(int(marker.read_text()))
        original = self.snapshot()["alpha"]["pid"]
        operation = self.request("restart", "alpha")
        self.assertTrue(operation["pending"])
        self.assertTrue(self.request("status")["busy"])
        self.assertTrue(self.request("operation", operation=operation["id"])["pending"])

        def finished():
            result = self.request("operation", operation=operation["id"])
            return result if not result["pending"] else None

        self.assertTrue(self.wait_for(finished)["ok"])
        self.assertNotEqual(self.snapshot()["alpha"]["pid"], original)
        self.wait_for(lambda: not child.is_running() or child.status() == psutil.STATUS_ZOMBIE)


if __name__ == "__main__":
    unittest.main()
