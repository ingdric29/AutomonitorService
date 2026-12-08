import argparse
import time
from datetime import datetime

from rich.console import Console
from rich.table import Table
from rich.live import Live

from automonitor.modules.hardware import get_usage
from automonitor.core.utils import format_runtime
from automonitor.core.config import load_yaml
from automonitor.core.control import CONTROL_ACTIONS, request_manager
from automonitor.core.path import CONFIG_DIR


APPS_CONFIG = CONFIG_DIR / "apps.yaml"

console = Console()


# ============================================================
# CACHE CPU / RAM
# ============================================================

_usage_cache = {}
CACHE_TTL = 2


def get_usage_cached(pid):
    """
    Obtiene CPU y RAM utilizando una caché temporal.
    """

    if not pid:
        return "0%", "0MB"

    now = time.time()

    cached = _usage_cache.get(pid)

    if cached and now - cached["time"] < CACHE_TTL:
        return cached["cpu"], cached["mem"]

    try:
        cpu, mem = get_usage(pid)

    except Exception:
        cpu, mem = "0%", "0MB"

    _usage_cache[pid] = {
        "cpu": cpu,
        "mem": mem,
        "time": now
    }

    return cpu, mem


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


def build_table(data):

    programs = data.get(
        "programs",
        []
    )

    table = Table(
        title="Monitor de Programas",
        expand=True
    )

    table.add_column(
        "Programa",
        style="cyan",
        no_wrap=True
    )

    table.add_column(
        "Estado",
        justify="center"
    )

    table.add_column(
        "PID",
        justify="center"
    )

    table.add_column(
        "CPU",
        justify="right"
    )

    table.add_column(
        "RAM",
        justify="right"
    )

    table.add_column(
        "Inicio"
    )

    table.add_column(
        "Tiempo",
        justify="right"
    )

    rows = []

    for program in programs:

        name = program.get(
            "name",
            "N/A"
        )

        status = program.get(
            "status",
            {}
        )

        running = status.get(
            "running",
            False
        )

        pid = status.get(
            "pid"
        )

        last_start = status.get(
            "last_start"
        )

        # ----------------------------------------------------
        # Runtime
        # ----------------------------------------------------

        if running and last_start:

            runtime_str, runtime_sec = (
                format_runtime(
                    last_start
                )
            )

        else:

            runtime_str = "0s"
            runtime_sec = 0

        # ----------------------------------------------------
        # CPU / RAM
        # ----------------------------------------------------

        cpu, mem = get_usage_cached(
            pid
        )

        # ----------------------------------------------------
        # Estado
        # ----------------------------------------------------

        if running:

            estado = "[green]RUNNING[/green]"

        else:

            estado = "[red]STOPPED[/red]"

        rows.append({
            "name": name,
            "running": running,
            "pid": str(pid) if pid else "N/A",
            "cpu": cpu,
            "mem": mem,
            "start": (
                last_start
                if last_start
                else "N/A"
            ),
            "runtime": runtime_str,
            "runtime_sec": runtime_sec,
            "estado": estado
        })

    # --------------------------------------------------------
    # Orden
    # --------------------------------------------------------

    rows.sort(
        key=lambda x: (
            not x["running"],
            -x["runtime_sec"]
        )
    )

    # --------------------------------------------------------
    # Filas
    # --------------------------------------------------------

    for row in rows:

        table.add_row(
            row["name"],
            row["estado"],
            row["pid"],
            row["cpu"],
            row["mem"],
            row["start"],
            row["runtime"]
        )

    table.caption = (
        f"Actualizado: "
        f"{datetime.now().strftime('%H:%M:%S')}"
    )

    return table


# ============================================================
# MONITOR
# ============================================================

def run_monitor():

    with Live(
        console=console,
        screen=True,
        auto_refresh=False
    ) as live:

        while True:

            try:

                response = request_manager("status")
                if not response["ok"]:
                    raise ValueError(response["message"])

                data = response["status"]
                active_pids = {
                    row["status"]["pid"] for row in data["programs"]
                    if row["status"]["running"]
                }
                for pid in _usage_cache.keys() - active_pids:
                    del _usage_cache[pid]
                table = build_table(data)

                live.update(
                    table,
                    refresh=True
                )

                time.sleep(1)

            except KeyboardInterrupt:

                break

            except Exception as e:

                live.update(
                    f"[red]Error: {e}[/red]",
                    refresh=True
                )

                time.sleep(2)


# ============================================================
# CLI
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        prog="automonitor",
        description="Sistema de monitoreo y administración de AutoMonitor.",
    )
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("list", help="Muestra los programas configurados")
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
            run_monitor()
            return 0
        if args.command == "list":
            return command_list()
        response = request_manager(args.command, args.name)
    except OSError as error:
        console.print(f"Error de comunicación o de archivo: {error}", markup=False)
        return 1
    except ValueError as error:
        console.print(f"Error: {error}", markup=False)
        return 1
    console.print(response["message"], markup=False)
    return 0 if response["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
