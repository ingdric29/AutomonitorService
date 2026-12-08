import time

from automonitor.core.path import APPS_DIR
from automonitor.core.logging import setup_logger

from automonitor.modules.metrics import (
    get_cpu_temperature,
    get_cpu_usage,
    get_disk_usage_percent
)

from automonitor.core.db_tools import (
    db_conn,
    db_close,
    execute_query
)

# ===========================================
# Configuración
# ===========================================

health_monitor_dir = APPS_DIR / "health_monitor"

logger = setup_logger(
    name="health_monitor",
    log_file=health_monitor_dir / "health_monitor.log"
)

INTERVAL = 300   # 5 minutos


# ===========================================
# SQL
# ===========================================

INSERT_HEALTH_QUERY = """
INSERT INTO tbstaconcentrador
(
    tempcpu,
    usocpu,
    usomem
)
VALUES
(
    %s,
    %s,
    %s
)
"""


# ===========================================
# Funciones
# ===========================================

def collect_metrics():

    return {
        "temperature": get_cpu_temperature(),
        "cpu": get_cpu_usage(),
        "disk": get_disk_usage_percent()
    }


def save_metrics(conexion, metrics):

    execute_query(
        conexion,
        INSERT_HEALTH_QUERY,
        (
            metrics["temperature"],
            metrics["cpu"],
            metrics["disk"]
        ),
        commit=True
    )


# ===========================================
# Programa principal
# ===========================================

def main():

    while True:

        conexion = None

        try:

            conexion, _ = db_conn()

            metrics = collect_metrics()

            # Solo guardar si todas las métricas fueron obtenidas
            if None not in metrics.values():
                save_metrics(conexion, metrics)

        except Exception as e:

            logger.exception(f"Health Monitor: {e}")

        finally:

            db_close(conexion)

        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()