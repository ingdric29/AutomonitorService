import argparse
import time
from datetime import datetime
from pathlib import Path

import psutil
import yaml
from rich.console import Console
from rich.table import Table
from rich.live import Live
from rich.text import Text

from automonitor.core.utils import format_runtime
from automonitor.core.config import load_yaml
from automonitor.core.control import CONTROL_ACTIONS, request_manager, run_command
from automonitor.core.path import CONFIG_DIR
from automonitor.core.programs import parse_config


APPS_CONFIG = CONFIG_DIR / "apps.yaml"

console = Console()


class ProcessMetrics:
    def __init__(self):
        self.samples = {}

    def sample(self, pid, started):
        if not pid:
            return "-", "-"
        try:
            process = psutil.Process(pid)
            identity = (pid, started, process.create_time())
            with process.oneshot():
                times = process.cpu_times()
                cpu_seconds = times.user + times.system
                memory = process.memory_info().rss
        except psutil.Error:
            return "-", "-"

        now = time.monotonic()
        previous = self.samples.get(identity)
        self.samples[identity] = (now, cpu_seconds)
        cpu = "-"
        if previous and now > previous[0]:
            cpu = f"{max(0, (cpu_seconds - previous[1]) / (now - previous[0])):.1%}"
        return cpu, f"{memory / (1024 * 1024):.1f} MB"


def command_list():
    """
    Muestra los programas configurados en apps.yaml.
    """

    data = load_yaml(APPS_CONFIG)

    programs = data.get("programs", [])

    if not programs:

        console.print(
            "[yellow]No hay programas configurados.[/yellow]"
        )

        return 0

    console.print(
        "\n[bold cyan]Programas configurados:[/bold cyan]\n"
    )

    for program in programs:

        name = program.get(
            "name",
            "N/A"
        )

        enabled = program.get(
            "enabled",
            False
        )

        restart = program.get(
            "restart",
            False
        )

        if enabled:

            enabled_text = "[green]ENABLED[/green]"

        else:

            enabled_text = "[red]DISABLED[/red]"

        if restart:

            restart_text = "[yellow]RESTART[/yellow]"

        else:

            restart_text = ""

        console.print(
            f"  {name} - "
            f"{enabled_text} "
            f"{restart_text}"
        )

    console.print()

    return 0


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


def run_monitor():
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


def main():
    parser = argparse.ArgumentParser(
        prog="automonitor",
        description="Sistema de monitoreo y administración de AutoMonitor.",
    )
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("list", help="Muestra los programas configurados")
    validate = commands.add_parser("validate", help="Valida un catálogo sin aplicarlo")
    validate.add_argument("path", nargs="?", type=Path, default=APPS_CONFIG)
    descriptions = {
        "kill": "Termina el proceso supervisado",
        "enable": "Habilita e inicia un programa",
        "disable": "Deshabilita y detiene un programa",
        "restart": "Reinicia un programa",
    }
    for action in CONTROL_ACTIONS:
        command = commands.add_parser(action, help=descriptions[action])
        command.add_argument("name", help="Nombre del programa")

    args = parser.parse_args()
    try:
        if args.command is None:
            try:
                run_monitor()
            except KeyboardInterrupt:
                pass
            return 0
        if args.command == "list":
            return command_list()
        if args.command == "validate":
            _, programs = parse_config(args.path.read_bytes())
            console.print(f"Configuración válida: {len(programs)} programa(s)")
            return 0
        response = run_command(
            args.command, args.name,
            lambda operation: console.print(f"Orden aceptada: {operation}", markup=False),
        )
    except OSError as error:
        console.print(f"Error de comunicación o de archivo: {error}", markup=False)
        return 1
    except (ValueError, yaml.YAMLError) as error:
        console.print(f"Error: {error}", markup=False)
        return 1
    console.print(response["message"], markup=False)
    return 0 if response["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
