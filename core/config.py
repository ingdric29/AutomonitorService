
import json
import os
from pathlib import Path

import yaml


# ===========================================
# Lectura de configuraciones
# ===========================================

def load_yaml(path):
    path = Path(path)

    if not path.exists():
        return {}

    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_json(path):
    path = Path(path)

    if not path.exists():
        return {}

    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_config(path):
    """
    Carga una configuración según su extensión.
    Formatos admitidos: YAML y JSON.
    """
    path = Path(path)
    extension = path.suffix.lower()

    if extension in (".yaml", ".yml"):
        return load_yaml(path)

    if extension == ".json":
        return load_json(path)

    raise ValueError(
        f"Formato de configuración no admitido: {extension}"
    )


# ===========================================
# Escritura de configuraciones
# ===========================================

def save_yaml(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(
            data,
            f,
            default_flow_style=False,
            allow_unicode=True
        )


def save_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as f:
        json.dump(
            data,
            f,
            indent=4,
            ensure_ascii=False
        )


def save_config(path, data):
    """
    Guarda una configuración según su extensión.
    Formatos admitidos: YAML y JSON.
    """
    path = Path(path)
    extension = path.suffix.lower()

    if extension in (".yaml", ".yml"):
        save_yaml(path, data)
        return

    if extension == ".json":
        save_json(path, data)
        return

    raise ValueError(
        f"Formato de configuración no admitido: {extension}"
    )
