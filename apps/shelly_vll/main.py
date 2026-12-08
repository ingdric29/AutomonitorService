import os
from pathlib import Path

import time

from automonitor.core.config import load_config
from automonitor.core.path import APPS_DIR, LOG_DIR
from automonitor.core.logging import setup_logger

from .modbus_client import ModbusHandler
from .database import guardar_datos
from .calculos import calcular_sistema_trifasico


CONFIG_PATH = APPS_DIR / "shelly_vll" / "config.json"

logger = setup_logger(
    "shelly_vll",
    LOG_DIR / "shelly_vll.log"
)


def cargar_configuracion():
    config = load_config(CONFIG_PATH)

    if not config:
        raise ValueError(
            f"Configuración vacía o inexistente: {CONFIG_PATH}"
        )

    return config


def iniciar_monitoreo():
    logger.info("Iniciando monitoreo Shelly VLL.")
    heartbeat = os.environ.get("AUTOMONITOR_HEARTBEAT")

    fallo_modbus_reportado = False
    fallo_lectura_reportado = False
    fallo_bd_reportado = False

    while True:
        modbus = None

        try:
            config = cargar_configuracion()

            conexion = config["conexion"]
            info = config["dispositivo_info"]
            registros = config["registros"]

            intervalo = config.get("muestreo_segundos", 30)

            if intervalo <= 0:
                raise ValueError(
                    "muestreo_segundos debe ser mayor que cero."
                )

            # Crear y conectar el cliente Modbus.
            modbus = ModbusHandler(
                conexion["ip"],
                conexion["puerto"],
                conexion["unit_id"]
            )

            modbus.conectar()

            if not modbus.esta_conectado():
                if not fallo_modbus_reportado:
                    logger.warning(
                        "No se pudo conectar por Modbus a %s:%s "
                        "(unit_id=%s).",
                        conexion["ip"],
                        conexion["puerto"],
                        conexion["unit_id"]
                    )
                    fallo_modbus_reportado = True

                time.sleep(5)
                continue

            if fallo_modbus_reportado:
                logger.info("Conexión Modbus recuperada.")
                fallo_modbus_reportado = False

            # Ciclo de lectura.
            while True:

                # Comprobar conexión.
                if not modbus.esta_conectado():
                    if not fallo_modbus_reportado:
                        logger.warning(
                            "Se perdió la conexión Modbus."
                        )
                        fallo_modbus_reportado = True

                    modbus.conectar()

                    if not modbus.esta_conectado():
                        time.sleep(intervalo)
                        continue

                    logger.info("Conexión Modbus recuperada.")
                    fallo_modbus_reportado = False

                # Leer voltajes.
                voltajes = modbus.leer_floats(
                    registros["voltajes"]
                )

                # Leer corrientes.
                corrientes = modbus.leer_floats(
                    registros["corrientes"]
                )

                # Leer factores de potencia.
                factores_potencia = modbus.leer_floats(
                    registros["factores_potencia"]
                )

                # Validar que las lecturas hayan sido exitosas.
                if (
                    voltajes is None
                    or corrientes is None
                    or factores_potencia is None
                ):
                    if not fallo_lectura_reportado:
                        logger.warning(
                            "Falló la lectura de voltajes, corrientes "
                            "o factores de potencia."
                        )
                        fallo_lectura_reportado = True

                    time.sleep(intervalo)
                    continue

                # Validar que haya tres valores por magnitud.
                if (
                    len(voltajes) < 3
                    or len(corrientes) < 3
                    or len(factores_potencia) < 3
                ):
                    if not fallo_lectura_reportado:
                        logger.warning(
                            "Lectura incompleta: se requieren tres "
                            "voltajes, corrientes y factores de potencia."
                        )
                        fallo_lectura_reportado = True

                    time.sleep(intervalo)
                    continue

                if fallo_lectura_reportado:
                    logger.info("Lecturas Modbus recuperadas.")
                    fallo_lectura_reportado = False

                # Calcular magnitudes trifásicas y promedios.
                resultados = calcular_sistema_trifasico(
                    voltajes[0],
                    voltajes[1],
                    voltajes[2],
                    corrientes[0],
                    corrientes[1],
                    corrientes[2],
                    factores_potencia[0],
                    factores_potencia[1],
                    factores_potencia[2]
                )

                # Información de seguimiento para la base de datos.
                rastro_base = (
                    f"{info['nombre']};"
                    f"{conexion['ip']}:{conexion['puerto']};"
                    f"idslave={conexion['unit_id']}"
                )

                # Guardar resultados.
                exito_bd = guardar_datos(
                    resultados,
                    info,
                    rastro_base
                )

                if not exito_bd:
                    if not fallo_bd_reportado:
                        logger.error(
                            "No se pudieron guardar las lecturas. "
                            "Se reintentará en 5 segundos."
                        )
                        fallo_bd_reportado = True

                    break

                if heartbeat:
                    try:
                        Path(heartbeat).touch(exist_ok=True)
                    except OSError as error:
                        logger.warning("No se pudo actualizar el indicador de salud: %s", error)

                if fallo_bd_reportado:
                    logger.info(
                        "Guardado en base de datos recuperado."
                    )
                    fallo_bd_reportado = False

                # Mostrar resultados sin llenar el log.
                print(
                    f"OK - V_LL: {resultados['rVoltajeLL']} V | "
                    f"I_Prom: {resultados['rCorrienteProm']} A | "
                    f"FP_Prom: {resultados['rFPTotal']}",
                    end="\r",
                    flush=True
                )

                time.sleep(intervalo)

        except KeyboardInterrupt:
            logger.info("Monitoreo detenido por el usuario.")
            break

        except Exception:
            logger.exception(
                "Excepción inesperada en el monitoreo."
            )

        finally:
            if modbus is not None:
                try:
                    modbus.cerrar()
                except Exception:
                    logger.exception(
                        "Error al cerrar la conexión Modbus."
                    )

        # Pausa antes de intentar iniciar nuevamente.
        time.sleep(5)

    logger.info("Monitoreo finalizado.")


if __name__ == "__main__":
    try:
        iniciar_monitoreo()
    except KeyboardInterrupt:
        pass
    except Exception:
        logger.exception(
            "El programa finalizó por un error crítico."
        )
        raise
