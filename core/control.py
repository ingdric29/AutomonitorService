"""Canal local entre el Manager y el Monitor."""

import json
import socket
import time

from automonitor.core.path import CONFIG_DIR

CONTROL_SOCKET = CONFIG_DIR / ".manager.sock"
CONTROL_ACTIONS = ("enable", "disable", "restart", "kill")
MAX_REQUEST = 4096
MAX_RESPONSE = 1024 * 1024


def request_manager(action, name=None, *, timeout=8, operation=None):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(timeout)
        client.connect(str(CONTROL_SOCKET))
        client.sendall(json.dumps({"action": action, "name": name, "id": operation}).encode() + b"\n")
        with client.makefile("rb") as stream:
            response = json.loads(stream.readline(MAX_RESPONSE + 1))
    return response


def run_command(action, name, on_accepted):
    response = request_manager(action, name)
    if not response.get("pending"):
        return response
    operation = response["id"]
    on_accepted(operation)
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        try:
            response = request_manager("operation", timeout=1, operation=operation)
        except (OSError, ValueError):
            # A lost reply is not evidence that an accepted order failed.
            pass
        else:
            if not response.get("pending"):
                return response
        time.sleep(0.2)
    return {"ok": False, "message": f"Resultado sin confirmar. Orden: {operation}"}
