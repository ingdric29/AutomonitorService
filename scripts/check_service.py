"""Verify that the Manager responds and that enabled children remain alive."""

import argparse
import sys
import time

import psutil
import yaml

from automonitor.core.control import request_manager
from automonitor.core.path import CONFIG_DIR
from automonitor.core.programs import parse_config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manager_pid", type=int, help="MainPID del servicio")
    args = parser.parse_args()
    if args.manager_pid <= 0:
        parser.error("MainPID debe ser positivo")
    try:
        _, programs = parse_config((CONFIG_DIR / "apps.yaml").read_bytes())
    except (OSError, ValueError, yaml.YAMLError) as error:
        print(error, file=sys.stderr)
        return 1

    names = {name for name, program in programs.items() if program.enabled}
    previous = None
    stable_since = time.monotonic()
    deadline = stable_since + 25
    detail = "No se recibió un estado estable"
    while time.monotonic() < deadline:
        try:
            response = request_manager("status", timeout=1)
            if not response["ok"]:
                raise ValueError(response["message"])
            snapshot = response["status"]
            if snapshot.get("config_error"):
                raise ValueError(snapshot["config_error"])
            rows = {row["name"]: row["status"] for row in snapshot["programs"]}
            pids = {}
            for name in sorted(names):
                status = rows.get(name, {})
                if status.get("running") and status.get("pid"):
                    try:
                        child = psutil.Process(status["pid"])
                        if child.ppid() == args.manager_pid and child.status() != psutil.STATUS_ZOMBIE:
                            pids[name] = (child.pid, child.create_time())
                    except psutil.NoSuchProcess:
                        continue
            missing = names - pids.keys()
            if missing:
                raise ValueError("Programas sin PID estable: " + ", ".join(sorted(missing)))
            if pids != previous:
                previous = pids
                stable_since = time.monotonic()
            elif time.monotonic() - stable_since >= 3:
                print(f"Manager disponible. {len(pids)} programa(s) habilitado(s) con PID estable.")
                return 0
            detail = "Los PID siguieron cambiando durante la comprobación"
        except (OSError, ValueError, psutil.Error) as error:
            detail = str(error)
            previous = None
        time.sleep(0.25)

    print(f"El servicio no quedó listo: {detail}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
