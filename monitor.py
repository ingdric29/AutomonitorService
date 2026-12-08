import argparse
from pathlib import Path

import yaml
from rich.console import Console

from automonitor.core.config import load_yaml
from automonitor.core.monitor_view import run_monitor
from automonitor.core.control import CONTROL_ACTIONS, request_manager, run_command
from automonitor.core.path import CONFIG_DIR
from automonitor.core.programs import parse_config


APPS_CONFIG = CONFIG_DIR / "apps.yaml"

console = Console()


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


def main():
    parser = argparse.ArgumentParser(
        prog="automonitor",
        description="Sistema de monitoreo y administración de AutoMonitor.",
    )
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("list", help="Muestra los programas configurados")
    validate = commands.add_parser("validate", help="Valida un catálogo sin aplicarlo")
    validate.add_argument("path", nargs="?", type=Path, default=APPS_CONFIG)
    operation = commands.add_parser("operation", help="Consulta el resultado de una orden")
    operation.add_argument("id", help="Identificador mostrado al aceptar la orden")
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
                run_monitor(console)
            except KeyboardInterrupt:
                pass
            return 0
        if args.command == "list":
            return command_list()
        if args.command == "validate":
            _, programs = parse_config(args.path.read_bytes())
            console.print(f"Configuración válida: {len(programs)} programa(s)")
            return 0
        if args.command == "operation":
            response = request_manager("operation", operation=args.id)
            if response.get("pending"):
                console.print("Orden en curso", markup=False)
                return 0
        else:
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
