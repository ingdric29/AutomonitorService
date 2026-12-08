#!/usr/bin/env python3

import time
from pathlib import Path

from automonitor.core.config import load_yaml
from automonitor.core.logging import setup_logger
from automonitor.core.path import (
    CONFIG_DIR,
    LOG_DIR,
    APPS_DIR,
    BASE_DIR,
    SCRIPTS_DIR,
)

# =====================================================
# Configuración
# =====================================================

CONFIG_FILE = CONFIG_DIR / "logs.yaml"

logger = setup_logger(
    "log_manager",
    LOG_DIR / "automonitor.log"
)

# =====================================================
# Alias de directorios
# =====================================================

PATH_MAP = {
    "BASE_DIR": BASE_DIR,
    "CONFIG_DIR": CONFIG_DIR,
    "LOG_DIR": LOG_DIR,
    "APPS_DIR": APPS_DIR,
    "SCRIPTS_DIR": SCRIPTS_DIR,
}

# =====================================================
# Utilidades
# =====================================================

def resolve_path(path: str) -> Path:
    """
    Convierte una ruta del YAML en una ruta real.
    """

    path = path.strip()

    if path.startswith("./"):
        return BASE_DIR / path[2:]

    for alias, base in PATH_MAP.items():

        if path == alias:
            return base

        if path.startswith(alias + "/"):
            relative = path[len(alias) + 1:]
            return base / relative

    return Path(path).expanduser()


def directory_size(path: Path) -> int:
    """
    Devuelve el tamaño total del directorio.
    """

    total = 0

    for file in path.rglob("*"):

        if file.is_file():

            try:
                total += file.stat().st_size
            except OSError:
                pass

    return total


def get_files(path: Path):
    """
    Devuelve todos los archivos ordenados
    del más antiguo al más reciente.
    """

    files = []

    for file in path.rglob("*"):

        if file.is_file():

            try:
                files.append(file)
            except OSError:
                pass

    files.sort(key=lambda f: f.stat().st_mtime)

    return files


# =====================================================
# Limpieza
# =====================================================

def clean_directory(path: Path, max_size_mb: float):

    limit = max_size_mb * 1024 * 1024

    current_size = directory_size(path)

    if current_size <= limit:
        return

    logger.warning(
        f"'{path}' excede el límite "
        f"({current_size/1024/1024:.1f} MB)"
    )

    removed = 0

    for file in get_files(path):

        if current_size <= limit:
            break

        try:

            size = file.stat().st_size

            file.unlink()

            current_size -= size

            removed += 1

            logger.warning(
                f"Eliminado: {file.name} "
                f"({size/1024/1024:.2f} MB)"
            )

        except Exception as e:

            logger.error(
                f"No se pudo eliminar {file}: {e}"
            )

    logger.info(
        f"{removed} archivo(s) eliminados. "
        f"Tamaño actual: "
        f"{current_size/1024/1024:.1f} MB"
    )


# =====================================================
# Principal
# =====================================================

def run():

    config = load_yaml(CONFIG_FILE)

    manager = config.get("log_manager", {})

    if not manager.get("enabled", True):
        return

    interval = manager.get("interval", 300)

    directories = manager.get("directories", [])

    while True:

        for directory in directories:

            path = resolve_path(directory["path"])

            if not path.exists():
                continue

            clean_directory(
                path,
                directory["max_size_mb"]
            )

        time.sleep(interval)


if __name__ == "__main__":
    run()