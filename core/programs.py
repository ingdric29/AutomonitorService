"""Validation and parsing of the supervision catalog."""

from __future__ import annotations

import math
import shlex
from dataclasses import dataclass

import yaml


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
