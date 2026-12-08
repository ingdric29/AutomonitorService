import argparse
import os
import signal
import time
from datetime import datetime

from rich.console import Console
from rich.table import Table
from rich.live import Live

from automonitor.modules.hardware import get_usage
from automonitor.core.utils import format_runtime
from automonitor.core.config import load_yaml, save_yaml
from automonitor.core.path import CONFIG_DIR


APPS_CONFIG = CONFIG_DIR / "apps.yaml"
APPS_STATUS = CONFIG_DIR / "apps_status.yaml"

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


# ============================================================
# UTILIDADES
# ============================================================

def find_program(data, name):
    """
    Busca un programa por nombre dentro de programs.
    """

    for program in data.get("programs", []):

        if program.get("name") == name:
            return program

    return None


def process_exists(pid):
    """
    Comprueba si existe un proceso con el PID indicado.
    """

    if not pid:
        return False

    try:

        os.kill(pid, 0)
        return True

    except ProcessLookupError:

        return False

    except PermissionError:

        return True

    except Exception:

        return False


# ============================================================
# LIST
# ============================================================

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
            True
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


# ============================================================
# KILL
# ============================================================

def command_kill(name):
    """
    Terminación forzada inmediata del proceso.

    IMPORTANTE:
    No modifica enabled ni restart.
    El manager puede detectar posteriormente la terminación
    como un crash y volver a iniciar el programa.
    """

    status_data = load_yaml(APPS_STATUS)

    program = find_program(
        status_data,
        name
    )

    if not program:

        console.print(
            f"[red]Programa no encontrado: {name}[/red]"
        )

        return 1

    status = program.setdefault(
        "status",
        {}
    )

    pid = status.get("pid")

    if not pid:

        console.print(
            f"[yellow]{name} no tiene un PID asociado.[/yellow]"
        )

        return 0

    if not process_exists(pid):

        console.print(
            f"[yellow]El proceso {name} "
            f"(PID {pid}) ya no existe.[/yellow]"
        )

        status["running"] = False
        status["pid"] = None

        save_yaml(
            APPS_STATUS,
            status_data
        )

        return 0

    console.print(
        f"[red]Terminando forzosamente[/red] "
        f"[cyan]{name}[/cyan] "
        f"(PID {pid})..."
    )

    try:

        os.kill(
            pid,
            signal.SIGKILL
        )

    except ProcessLookupError:

        console.print(
            f"[yellow]El proceso ya había terminado.[/yellow]"
        )

    except Exception as e:

        console.print(
            f"[red]Error terminando PID {pid}: {e}[/red]"
        )

        return 1

    status["running"] = False
    status["pid"] = None

    save_yaml(
        APPS_STATUS,
        status_data
    )

    # Eliminar de la caché
    _usage_cache.pop(
        pid,
        None
    )

    console.print(
        f"[green]{name} terminado correctamente.[/green]"
    )

    return 0


# ============================================================
# ENABLE
# ============================================================

def command_enable(name):
    """
    Habilita un programa en apps.yaml.
    """

    data = load_yaml(
        APPS_CONFIG
    )

    program = find_program(
        data,
        name
    )

    if not program:

        console.print(
            f"[red]Programa no encontrado: {name}[/red]"
        )

        return 1

    if program.get(
        "enabled",
        False
    ):

        console.print(
            f"[yellow]{name} ya está habilitado.[/yellow]"
        )

        return 0

    program["enabled"] = True

    save_yaml(
        APPS_CONFIG,
        data
    )

    console.print(
        f"[green]{name} habilitado correctamente.[/green]"
    )

    return 0


# ============================================================
# DISABLE
# ============================================================

def command_disable(name):
    """
    Deshabilita un programa.

    El manager detectará enabled=false y será quien
    termine correctamente el proceso.
    """

    data = load_yaml(
        APPS_CONFIG
    )

    program = find_program(
        data,
        name
    )

    if not program:

        console.print(
            f"[red]Programa no encontrado: {name}[/red]"
        )

        return 1

    if not program.get(
        "enabled",
        False
    ):

        console.print(
            f"[yellow]{name} ya está deshabilitado.[/yellow]"
        )

        return 0

    program["enabled"] = False

    save_yaml(
        APPS_CONFIG,
        data
    )

    console.print(
        f"[yellow]{name} deshabilitado correctamente.[/yellow]"
    )

    return 0


# ============================================================
# RESTART
# ============================================================

def command_restart(name):
    """
    Solicita al manager el reinicio del programa.

    El manager se encarga de:
        1. Detectar restart=true.
        2. Terminar el proceso.
        3. Actualizar el estado.
        4. Poner restart=false.
        5. Volver a iniciar el programa.
    """

    data = load_yaml(
        APPS_CONFIG
    )

    program = find_program(
        data,
        name
    )

    if not program:

        console.print(
            f"[red]Programa no encontrado: {name}[/red]"
        )

        return 1

    if not program.get(
        "enabled",
        False
    ):

        console.print(
            f"[yellow]{name} está deshabilitado.[/yellow]"
        )

        console.print(
            "[yellow]Habilítalo antes de reiniciarlo.[/yellow]"
        )

        return 1

    # Solicitar reinicio al manager
    program["restart"] = True

    save_yaml(
        APPS_CONFIG,
        data
    )

    console.print(
        f"[cyan]Solicitud de reinicio enviada para "
        f"{name}.[/cyan]"
    )

    return 0


# ============================================================
# TABLA
# ============================================================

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

                data = load_yaml(
                    APPS_STATUS
                )

                table = build_table(
                    data
                )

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
        description=(
            "Sistema de monitoreo y "
            "administración de AutoMonitor."
        )
    )

    subparsers = parser.add_subparsers(
        dest="command"
    )

    # --------------------------------------------------------
    # LIST
    # --------------------------------------------------------

    subparsers.add_parser(
        "list",
        help=(
            "Muestra los programas "
            "configurados en apps.yaml."
        )
    )

    # --------------------------------------------------------
    # KILL
    # --------------------------------------------------------

    kill_parser = subparsers.add_parser(
        "kill",
        help=(
            "Termina forzosamente el proceso "
            "asociado a un programa."
        )
    )

    kill_parser.add_argument(
        "name",
        help="Nombre del programa."
    )

    # --------------------------------------------------------
    # ENABLE
    # --------------------------------------------------------

    enable_parser = subparsers.add_parser(
        "enable",
        help="Habilita un programa."
    )

    enable_parser.add_argument(
        "name",
        help="Nombre del programa."
    )

    # --------------------------------------------------------
    # DISABLE
    # --------------------------------------------------------

    disable_parser = subparsers.add_parser(
        "disable",
        help=(
            "Deshabilita un programa. "
            "El manager detendrá el proceso."
        )
    )

    disable_parser.add_argument(
        "name",
        help="Nombre del programa."
    )

    # --------------------------------------------------------
    # RESTART
    # --------------------------------------------------------

    restart_parser = subparsers.add_parser(
        "restart",
        help=(
            "Solicita al manager el reinicio "
            "de un programa."
        )
    )

    restart_parser.add_argument(
        "name",
        help="Nombre del programa."
    )

    # --------------------------------------------------------
    # PARSE
    # --------------------------------------------------------

    args = parser.parse_args()

    # --------------------------------------------------------
    # Sin argumentos = MONITOR
    # --------------------------------------------------------

    if args.command is None:

        run_monitor()

        return 0

    # --------------------------------------------------------
    # COMMANDS
    # --------------------------------------------------------

    if args.command == "list":

        return command_list()

    if args.command == "kill":

        return command_kill(
            args.name
        )

    if args.command == "enable":

        return command_enable(
            args.name
        )

    if args.command == "disable":

        return command_disable(
            args.name
        )

    if args.command == "restart":

        return command_restart(
            args.name
        )

    return 0


if __name__ == "__main__":
    main()