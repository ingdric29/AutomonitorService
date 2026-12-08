#!/usr/bin/env python3

import sys
from datetime import datetime
import psutil

from automonitor.modules.network import get_network_interfaces
from automonitor.modules.hardware import get_hardware_info

from automonitor.core.logging import setup_logger
from automonitor.core.config import load_yaml, save_yaml
from automonitor.core.utils import (
    get_hostname,
    get_device_id,
    get_timestamp,
    get_date,
    bytes_to_gb,
    clean_dict,
    dict_changed
)

from automonitor.core.path import CONFIG_DIR, LOG_DIR

# =========================
# Paths
# =========================
IDENTITY_PATH = CONFIG_DIR / "identity.yaml"
STATUS_PATH = CONFIG_DIR / "status.yaml"
LOG_PATH = LOG_DIR / "automonitor.log"

# =========================
# Logger
# =========================
logger = setup_logger("automonitor", LOG_PATH)

# ----------------------------
# Info hardware extra
# ----------------------------
def get_model():
    try:
        with open("/proc/device-tree/model") as f:
            return f.read().strip()
    except:
        logger.warning("No se pudo leer modelo")
        return None

def get_serial():
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if "Serial" in line:
                    return line.split(":")[1].strip()
    except:
        logger.warning("No se pudo leer serial")
        return None

# ----------------------------
# Estado dinámico
# ----------------------------
def get_status():
    try:
        data = {
            "timestamp": get_timestamp(),
            "uptime": str(datetime.now() - datetime.fromtimestamp(psutil.boot_time())),
            "cpu_load": psutil.getloadavg()[0],
            "ram_used_gb": bytes_to_gb(psutil.virtual_memory().used),
        }

        return clean_dict(data)

    except Exception as e:
        logger.error(f"Error estado: {e}")
        return {}

# ----------------------------
# INIT
# ----------------------------
def create_identity():
    data = {
        "device": clean_dict({
            "hostname": get_hostname(),
            "device_id": get_device_id(),
            "modelo": get_model(),
            "serial_number": get_serial()
        }),
        "hardware": clean_dict(get_hardware_info()),
        "network": {
            "interfaces": get_network_interfaces()
        },
        "system": {
            "fecha_puesta_en_marcha": get_date()
        }
    }

    save_yaml(IDENTITY_PATH, data)
    logger.info("Identity creada")

# ----------------------------
# UPDATE
# ----------------------------
def update_status():
    old_data = load_yaml(STATUS_PATH)

    new_data = {
        "status": get_status(),
        "system": {
            "ultima_actualizacion": get_timestamp(),
            "ultimo_reinicio": datetime.fromtimestamp(
                psutil.boot_time()
            ).strftime("%Y-%m-%d %H:%M:%S")
        }
    }

    new_data = clean_dict(new_data)

    if dict_changed(old_data, new_data):
        save_yaml(STATUS_PATH, new_data)
        logger.info("Status actualizado (cambios detectados)")
    else:
        logger.info("Sin cambios en status")

# ----------------------------
# MAIN
# ----------------------------
def main():
    if len(sys.argv) < 2:
        print("Uso: python3 -m automonitor.automonitor [init|update]")
        sys.exit(1)

    cmd = sys.argv[1]

    if cmd == "init":
        create_identity()
    elif cmd == "update":
        update_status()
    else:
        print("Comando no válido")