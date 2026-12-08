"""Interactive Monitor view."""

import time
from datetime import datetime

from rich.live import Live
from rich.table import Table
from rich.text import Text

from automonitor.core.control import request_manager
from automonitor.core.process_metrics import ProcessMetrics
from automonitor.core.utils import format_runtime


PHASES = {
    "running": ("RUNNING", "green"),
    "ready": ("ACTIVO", "green"),
    "starting": ("ESPERANDO SEÑAL", "cyan"),
    "stale": ("SIN ACTIVIDAD", "yellow"),
    "retrying": ("REINTENTO", "yellow"),
    "disabled": ("DESHABILITADO", "dim"),
    "stopped": ("DETENIDO", "red"),
}


def build_table(data, metrics):
    table = Table(title="Monitor de Programas", expand=True)
    table.add_column("Programa", style="cyan", no_wrap=True)
    table.add_column("Estado", justify="center")
    table.add_column("PID", justify="center")
    table.add_column("CPU", justify="right")
    table.add_column("RAM", justify="right")
    table.add_column("Inicio")
    table.add_column("Tiempo", justify="right")
    table.add_column("Salida / error", overflow="fold")

    rows = []
    active_pids = set()
    for program in data.get("programs", []):
        status = program["status"]
        running = status.get("running", False)
        pid = status.get("pid") if running else None
        started = status.get("last_start")
        if pid:
            active_pids.add(pid)
        cpu, mem = metrics.sample(pid, started)
        runtime, elapsed = format_runtime(started) if running and started else ("-", 0)
        phase = status.get("phase", "running" if running else "stopped")
        label, color = PHASES.get(phase, PHASES["stopped"])
        issue = status.get("last_error")
        exit_code = status.get("last_exit_code")
        if not issue and exit_code is not None:
            issue = f"Salida {exit_code}"
        cells = (
            Text(program["name"]), Text(label, style=color), str(pid) if pid else "-",
            cpu, mem, started or "-", runtime, Text(issue or "-"),
        )
        rows.append(((not running, -elapsed), cells))

    for identity in list(metrics.samples):
        if identity[0] not in active_pids or metrics.samples[identity][0] < time.monotonic() - 5:
            del metrics.samples[identity]
    for _, cells in sorted(rows, key=lambda row: row[0]):
        table.add_row(*cells)

    error = data.get("config_error")
    if error:
        table.caption = Text(f"Configuración anterior en uso: {error}", style="yellow")
    else:
        table.caption = f"Actualizado: {datetime.now():%H:%M:%S}"
    return table


def run_monitor(console):
    metrics = ProcessMetrics()
    with Live(console=console, screen=True, auto_refresh=False) as live:
        while True:
            try:
                response = request_manager("status", timeout=1)
                if not response["ok"]:
                    raise ValueError(response["message"])
                view = build_table(response["status"], metrics)
                if response.get("busy"):
                    view.caption = Text(f"Manager ocupado · {view.caption}", style="yellow")
            except (OSError, ValueError) as error:
                metrics.samples.clear()
                view = Text(f"Manager no disponible: {error}", style="yellow")
            except KeyboardInterrupt:
                break
            live.update(view, refresh=True)
            time.sleep(1)
