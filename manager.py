#!/usr/bin/env python3
"""Supervisión de procesos y control local de AutoMonitor."""

from __future__ import annotations

import fcntl
import json
import math
import os
import shlex
import signal
import socket
import stat
import subprocess
import tempfile
import time
from collections import OrderedDict
from queue import Empty, Queue
from threading import Lock, Thread
from uuid import uuid4
from dataclasses import dataclass
from pathlib import Path

import yaml

from automonitor.core.control import CONTROL_ACTIONS, CONTROL_SOCKET, MAX_REQUEST
from automonitor.core.logging import setup_logger
from automonitor.core.path import APPS_DIR, CONFIG_DIR, LOG_DIR
from automonitor.core.utils import get_timestamp

APPS_CONFIG = CONFIG_DIR / "apps.yaml"
STATUS_FILE = CONFIG_DIR / "apps_status.yaml"
logger = setup_logger("apps_manager", LOG_DIR / "apps_manager.log")

POLL_SECONDS = 0.5
STABLE_SECONDS = 60
STOP_SECONDS = 3


def publish_yaml(path, data):
    """Replace a complete document without exposing a partial write."""
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as stream:
        temporary = stream.name
        try:
            try:
                os.fchmod(stream.fileno(), stat.S_IMODE(path.stat().st_mode))
            except FileNotFoundError:
                pass
            yaml.safe_dump(data, stream, sort_keys=False, allow_unicode=True)
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)


@dataclass(frozen=True)
class Program:
    command: tuple
    directory: str
    enabled: bool
    delay: float
    heartbeat_timeout: float | None


def parse_config(content):
    data = yaml.safe_load(content)
    if not isinstance(data, dict) or not isinstance(data.get("programs"), list):
        raise ValueError("apps.yaml debe contener una lista programs")

    programs = {}
    for row in data["programs"]:
        if not isinstance(row, dict):
            raise ValueError("Cada programa debe ser un mapa")
        name = row.get("name")
        if not isinstance(name, str) or not name.strip() or name in programs:
            raise ValueError(f"Nombre de programa inválido o duplicado: {name!r}")

        command = row.get("cmd")
        directory = row.get("cwd", ".")
        delay = row.get("restart_delay", 5)
        if not isinstance(command, str) or not isinstance(directory, str):
            raise ValueError(f"{name}: cmd y cwd deben ser cadenas")
        args = tuple(shlex.split(command))
        if not args or not args[0] or not directory or "\0" in command or "\0" in directory:
            raise ValueError(f"{name}: cmd o cwd inválido")
        if type(delay) not in (int, float) or not 0 <= delay < math.inf:
            raise ValueError(f"{name}: restart_delay debe ser un número no negativo")
        if any(type(row.get(key, False)) is not bool for key in ("enabled", "restart")):
            raise ValueError(f"{name}: enabled y restart deben ser booleanos")
        timeout = row.get("heartbeat_timeout")
        if timeout is not None and (type(timeout) not in (int, float) or not 0 < timeout < math.inf):
            raise ValueError(f"{name}: heartbeat_timeout debe ser un número positivo")
        programs[name] = Program(args, directory, row.get("enabled", False), delay, timeout)
    return data, programs


@dataclass
class Worker:
    settings: Program
    process: subprocess.Popen | None = None
    last_start: str | None = None
    last_exit_code: int | None = None
    last_error: str | None = None
    started_at: float = 0
    ready_at: float = 0
    failures: int = 0
    heartbeat: Path | None = None
    heartbeat_stamp: int = 0
    heartbeat_seen: float | None = None

    def start(self, name):
        try:
            env = os.environ.copy()
            env.pop("AUTOMONITOR_HEARTBEAT", None)
            if self.settings.heartbeat_timeout is not None:
                fd, path = tempfile.mkstemp(prefix=".manager-heartbeat-", dir=CONFIG_DIR)
                self.heartbeat = Path(path)
                os.close(fd)
                self.heartbeat_stamp = self.heartbeat.stat().st_mtime_ns
                self.heartbeat_seen = None
                env["AUTOMONITOR_HEARTBEAT"] = path
            self.process = subprocess.Popen(
                self.settings.command,
                cwd=APPS_DIR / self.settings.directory,
                stdin=subprocess.DEVNULL,
                env=env,
                start_new_session=True,
            )
        except (OSError, ValueError) as error:
            self.clear_heartbeat()
            self.last_error = str(error)
            self.schedule_retry()
            logger.error("%s: no se pudo iniciar: %s", name, error)
            return False
        self.started_at = time.monotonic()
        self.last_start = get_timestamp()
        self.last_error = None
        logger.info("%s: iniciado con PID %s", name, self.process.pid)
        return True

    def schedule_retry(self):
        self.failures += 1
        delay = max(self.settings.delay, POLL_SECONDS)
        if self.failures >= 5:
            delay = max(delay, 30)
        self.ready_at = time.monotonic() + delay

    def clear_heartbeat(self):
        if self.heartbeat is not None:
            self.heartbeat.unlink(missing_ok=True)
            self.heartbeat = None

    def phase(self):
        now = time.monotonic()
        if self.process is None:
            if not self.settings.enabled:
                return "disabled"
            return "retrying" if now < self.ready_at else "stopped"
        if self.heartbeat is None:
            return "running"

        try:
            stamp = self.heartbeat.stat().st_mtime_ns
        except FileNotFoundError:
            stamp = self.heartbeat_stamp
        if stamp != self.heartbeat_stamp:
            self.heartbeat_stamp = stamp
            self.heartbeat_seen = now
        if self.heartbeat_seen is not None:
            return "ready" if now - self.heartbeat_seen < self.settings.heartbeat_timeout else "stale"
        return "starting" if now - self.started_at < self.settings.heartbeat_timeout else "stale"

    def signal_group(self, sig):
        try:
            os.killpg(self.process.pid, sig)
        except ProcessLookupError:
            pass

    def collect_exit(self):
        # Keep the leader unreaped until the last group signal, so its PID
        # cannot be reused as the ID of another process group.
        self.signal_group(signal.SIGKILL)
        self.last_exit_code = self.process.wait(timeout=STOP_SECONDS)
        self.process = None
        self.clear_heartbeat()

    def exited(self):
        return os.waitid(os.P_PID, self.process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None

    def reap(self, name):
        if self.process is None or not self.exited():
            return
        self.collect_exit()
        if time.monotonic() - self.started_at >= STABLE_SECONDS:
            self.failures = 0
        self.schedule_retry()
        logger.warning("%s: terminó con código %s", name, self.last_exit_code)

    def stop(self, force=False):
        if self.process is None:
            return
        if not force:
            self.signal_group(signal.SIGTERM)
            deadline = time.monotonic() + STOP_SECONDS
            while not self.exited() and time.monotonic() < deadline:
                time.sleep(0.05)
        self.collect_exit()

    def clear_retry(self):
        self.failures = 0
        self.ready_at = 0


class Manager:
    def __init__(self):
        self.workers = {}
        self.config = None
        self.config_content = None
        self.config_error = None
        self.last_status = None
        self.stopping = False
        self.control_lock = Lock()
        self.requests = Queue()
        self.operations = OrderedDict()
        self.active_operation = None

    def reload(self):
        try:
            content = APPS_CONFIG.read_bytes()
            if content == self.config_content:
                self.config_error = None
                return
            config, programs = parse_config(content)
        except (OSError, ValueError, yaml.YAMLError) as error:
            message = str(error)
            if self.config_error != message:
                logger.error("Se conserva la última configuración válida: %s", error)
            self.config_error = message
            return

        pending = [row for row in config["programs"] if row.get("restart")]
        if pending:
            if APPS_CONFIG.read_bytes() != content:
                return
            for row in pending:
                row["restart"] = False
            publish_yaml(APPS_CONFIG, config)
            content = APPS_CONFIG.read_bytes()

        for name in self.workers.keys() - programs.keys():
            self.workers[name].stop()
            del self.workers[name]
        for name, settings in programs.items():
            if name not in self.workers:
                self.workers[name] = Worker(settings)
            worker = self.workers[name]
            if worker.settings != settings:
                previous = worker.settings
                if not settings.enabled or (
                    previous.command != settings.command
                    or previous.directory != settings.directory
                    or previous.heartbeat_timeout != settings.heartbeat_timeout
                ):
                    worker.stop()
                worker.settings = settings
                worker.clear_retry()
        for row in pending:
            worker = self.workers[row["name"]]
            worker.stop()
            worker.clear_retry()
        self.config = config
        self.config_content = content
        self.config_error = None

    def tick(self):
        self.reload()
        for name, worker in self.workers.items():
            worker.reap(name)
            if (
                not self.stopping
                and worker.settings.enabled
                and worker.process is None
                and time.monotonic() >= worker.ready_at
            ):
                worker.start(name)
        self.publish_status()

    def status(self):
        return {"config_error": self.config_error, "programs": [
            {"name": name, "status": {
                "running": worker.process is not None,
                "pid": worker.process.pid if worker.process else None,
                "last_start": worker.last_start,
                "last_exit_code": worker.last_exit_code,
                "last_error": worker.last_error,
                "enabled": worker.settings.enabled,
                "phase": worker.phase(),
            }}
            for name, worker in self.workers.items()
        ]}

    def publish_status(self):
        snapshot = self.status()
        if snapshot != self.last_status:
            publish_yaml(STATUS_FILE, snapshot)
            with self.control_lock:
                self.last_status = snapshot

    def action(self, action, name):
        self.reload()
        if name not in self.workers:
            raise ValueError(f"Programa no encontrado: {name}")
        worker = self.workers[name]
        worker.reap(name)

        if action in ("enable", "disable"):
            if self.config_error:
                raise ValueError("Corrige apps.yaml antes de cambiar la configuración")
            if APPS_CONFIG.read_bytes() != self.config_content:
                raise ValueError("apps.yaml cambió durante la solicitud. Vuelve a intentar")
            enabled = action == "enable"
            config = {
                **self.config,
                "programs": [
                    {**row, "enabled": enabled} if row["name"] == name else row
                    for row in self.config["programs"]
                ],
            }
            publish_yaml(APPS_CONFIG, config)
            self.reload()
            worker = self.workers[name]
            if not enabled:
                return {"ok": True, "message": f"{name}: deshabilitado y detenido"}
        elif action == "kill":
            if worker.process is None:
                raise ValueError(f"{name}: el Manager no tiene un proceso activo")
            worker.stop(force=True)
            worker.schedule_retry()
            return {"ok": True, "message": f"{name}: proceso terminado"}
        else:
            if not worker.settings.enabled:
                raise ValueError(f"{name}: el programa está deshabilitado")
            worker.stop()

        worker.clear_retry()
        if worker.process is None and not worker.start(name):
            detail = "quedó habilitado, pero " if action == "enable" else ""
            raise ValueError(f"{name}: {detail}no se pudo iniciar: {worker.last_error}")
        return {"ok": True, "message": f"{name}: en ejecución con PID {worker.process.pid}"}

    def submit(self, request):
        action, name = request.get("action"), request.get("name")
        with self.control_lock:
            if action == "status":
                return {
                    "ok": True, "status": self.last_status or {"programs": []},
                    "busy": self.active_operation is not None,
                }
            if action == "operation":
                operation = request.get("id")
                if not isinstance(operation, str) or operation not in self.operations:
                    raise ValueError("Operación desconocida")
                return self.operations[operation]
            if action not in CONTROL_ACTIONS or not isinstance(name, str):
                raise ValueError("Solicitud inválida")
            if self.stopping or self.active_operation is not None:
                raise ValueError("Manager ocupado. Vuelve a intentar")
            operation = uuid4().hex
            result = {"ok": True, "id": operation, "pending": True, "message": "Orden aceptada"}
            self.operations[operation] = result
            if len(self.operations) > 32:
                self.operations.popitem(last=False)
            self.active_operation = operation
            self.requests.put((operation, action, name))
            return result

    def process_request(self):
        try:
            operation, action, name = self.requests.get(timeout=POLL_SECONDS)
        except Empty:
            return
        try:
            if self.stopping:
                raise ValueError("Manager en apagado")
            result = self.action(action, name)
            self.publish_status()
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            result = {"ok": False, "message": str(error)}
        with self.control_lock:
            self.operations[operation] = {**result, "id": operation, "pending": False}
            self.active_operation = None

    def listen(self, server):
        while not self.stopping:
            try:
                connection, _ = server.accept()
            except socket.timeout:
                continue
            self.serve_request(connection)

    def serve_request(self, connection):
        with connection, connection.makefile("rb") as stream:
            connection.settimeout(POLL_SECONDS)
            try:
                raw = stream.readline(MAX_REQUEST + 1)
                if len(raw) > MAX_REQUEST or not raw.endswith(b"\n"):
                    raise ValueError("Solicitud incompleta o demasiado grande")
                request = json.loads(raw)
                if not isinstance(request, dict):
                    raise ValueError("Solicitud inválida")
                result = self.submit(request)
            except (ValueError, OSError, subprocess.SubprocessError) as error:
                result = {"ok": False, "message": str(error)}
            try:
                connection.sendall(json.dumps(result).encode() + b"\n")
            except OSError:
                logger.warning("El cliente cerró la conexión antes de recibir la respuesta")

    def shutdown(self):
        active = [(name, worker) for name, worker in self.workers.items() if worker.process]
        for name, worker in active:
            try:
                worker.signal_group(signal.SIGTERM)
            except OSError:
                logger.exception("%s: error al solicitar el apagado", name)

        deadline = time.monotonic() + STOP_SECONDS
        while active and time.monotonic() < deadline:
            pending = []
            for name, worker in active:
                if worker.exited():
                    worker.collect_exit()
                else:
                    pending.append((name, worker))
            active = pending
            if active:
                time.sleep(0.05)

        # Send all signals before waiting, even if one process reaps slowly.
        for name, worker in active:
            try:
                worker.signal_group(signal.SIGKILL)
            except OSError:
                logger.exception("%s: error al forzar el apagado", name)
        deadline = time.monotonic() + STOP_SECONDS
        for name, worker in active:
            try:
                worker.last_exit_code = worker.process.wait(
                    timeout=max(0, deadline - time.monotonic())
                )
                worker.process = None
                worker.clear_heartbeat()
            except (OSError, subprocess.SubprocessError):
                logger.exception("%s: error al recoger el proceso", name)
        self.publish_status()

    def run(self):
        def stop_manager(signum, frame):
            self.stopping = True

        signal.signal(signal.SIGINT, stop_manager)
        signal.signal(signal.SIGTERM, stop_manager)
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with CONTROL_SOCKET.with_suffix(".lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise SystemExit("Ya hay un Manager activo para este directorio")
            for heartbeat in CONFIG_DIR.glob(".manager-heartbeat-*"):
                heartbeat.unlink(missing_ok=True)
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
                if CONTROL_SOCKET.is_socket():
                    CONTROL_SOCKET.unlink()
                mask = os.umask(0o177)
                try:
                    server.bind(str(CONTROL_SOCKET))
                finally:
                    os.umask(mask)
                try:
                    CONTROL_SOCKET.chmod(0o600)
                    server.listen()
                    server.settimeout(POLL_SECONDS)
                    listener = Thread(target=self.listen, args=(server,))
                    listener.start()
                    try:
                        while not self.stopping:
                            self.tick()
                            self.process_request()
                    finally:
                        self.stopping = True
                        listener.join()
                finally:
                    try:
                        self.shutdown()
                    finally:
                        CONTROL_SOCKET.unlink()


def main():
    Manager().run()


if __name__ == "__main__":
    main()
