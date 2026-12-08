"""Canal local entre el Manager y el Monitor."""

import json
import socket

from automonitor.core.path import CONFIG_DIR

CONTROL_SOCKET = CONFIG_DIR / ".manager.sock"
CONTROL_ACTIONS = ("enable", "disable", "restart", "kill")
MAX_REQUEST = 4096
MAX_RESPONSE = 1024 * 1024


def request_manager(action, name=None, *, timeout=8):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(timeout)
        client.connect(str(CONTROL_SOCKET))
        client.sendall(json.dumps({"action": action, "name": name}).encode() + b"\n")
        with client.makefile("rb") as stream:
            response = json.loads(stream.readline(MAX_RESPONSE + 1))
    return response
