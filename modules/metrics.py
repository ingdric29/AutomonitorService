import subprocess
import psutil

from automonitor.core.logging import setup_logger
from automonitor.core.path import LOG_DIR

logger = setup_logger(
    name="metrics",
    log_file=LOG_DIR / "metrics.log"
)


def get_cpu_temperature():
    """
    Obtiene la temperatura del CPU (Raspberry Pi).
    Retorna None si no está disponible.
    """
    try:
        proceso = subprocess.run(
            ["vcgencmd", "measure_temp"],
            capture_output=True,
            text=True
        )

        salida = proceso.stdout.strip()

        if "=" in salida:
            return float(salida.split("=")[1].replace("'C", ""))

    except Exception as e:
        logger.error(f"Error obteniendo temperatura: {e}")

    return None


def get_cpu_usage():
    """
    Uso total del CPU.
    """
    try:
        return psutil.cpu_percent(interval=1)

    except Exception as e:
        logger.error(f"Error obteniendo uso de CPU: {e}")
        return None


def get_memory_usage():
    """
    Uso de memoria RAM.
    """
    try:
        return psutil.virtual_memory().percent

    except Exception as e:
        logger.error(f"Error obteniendo uso de memoria: {e}")
        return None


def get_disk_usage_percent():
    """
    Uso del disco (%).
    """
    try:
        return psutil.disk_usage("/").percent

    except Exception as e:
        logger.error(f"Error obteniendo uso de disco: {e}")
        return None


def get_metrics():
    """
    Devuelve todas las métricas en un solo diccionario.
    """
    return {
        "cpu_temp": get_cpu_temperature(),
        "cpu_usage": get_cpu_usage(),
        "memory_usage": get_memory_usage(),
        "disk_usage": get_disk_usage_percent()
    }