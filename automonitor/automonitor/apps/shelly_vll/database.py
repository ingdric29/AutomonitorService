from datetime import datetime

from automonitor.core.db_tools import db_close, db_conn
from automonitor.core.logging import setup_logger
from automonitor.core.path import APPS_DIR


SHELLYVLLLOGDIR = APPS_DIR / "shelly_vll/logs"

logger = setup_logger(
    "shelly_vll_database",
    SHELLYVLLLOGDIR / "shelly_vll_database.log",
)

_fallo_bd_reportado = False


def guardar_datos(lecturas_dict, info, rastro_base):
    """Guarda el histórico y actualiza los instantáneos en una transacción."""
    global _fallo_bd_reportado

    if not lecturas_dict:
        return True

    conexion = None
    cursor = None

    try:
        conexion, _ = db_conn()

        if not conexion.in_transaction:
            conexion.start_transaction()

        cursor = conexion.cursor()
        dispositivo = info["id"]
        concentrador = info["concentrador"]
        nombre = info["nombre"]

        # Serializa las escrituras de este código para el mismo dispositivo.
        cursor.execute(
            "SELECT id FROM tbdispositivos WHERE id = %s FOR UPDATE",
            (dispositivo,),
        )
        if cursor.fetchone() is None:
            raise ValueError(f"Dispositivo inexistente: {dispositivo}")

        ahora = datetime.now()

        sql_historico = """
            INSERT INTO tbvalores (
                fechatiempo,
                tag,
                valorstr,
                valorfloat,
                dispositivo,
                rastro,
                concentrador,
                nombredispositivo
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """

        sql_buscar_instantaneo = """
            SELECT id
            FROM tbinstantaneos
            WHERE dispositivo = %s AND tag = %s
            ORDER BY fechatiempo DESC, timedate DESC, id DESC
            LIMIT 1
            FOR UPDATE
        """

        sql_insertar_instantaneo = """
            INSERT INTO tbinstantaneos (
                fechatiempo,
                tag,
                valorstr,
                valorfloat,
                dispositivo,
                rastro,
                concentrador,
                nombredispositivo
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """

        sql_actualizar_instantaneo = """
            UPDATE tbinstantaneos
            SET timedate = CURRENT_TIMESTAMP(),
                fechatiempo = %s,
                valorstr = %s,
                valorfloat = %s,
                rastro = %s,
                concentrador = %s,
                nombredispositivo = %s
            WHERE id = %s
        """

        for tag, valor in lecturas_dict.items():
            rastro = f"{rastro_base};tag={tag}"
            valor_str = str(valor)
            valor_float = float(valor)

            parametros = (
                ahora,
                tag,
                valor_str,
                valor_float,
                dispositivo,
                rastro,
                concentrador,
                nombre,
            )

            cursor.execute(sql_historico, parametros)
            cursor.execute(sql_buscar_instantaneo, (dispositivo, tag))
            fila = cursor.fetchone()

            if fila is None:
                cursor.execute(sql_insertar_instantaneo, parametros)
            else:
                cursor.execute(
                    sql_actualizar_instantaneo,
                    (
                        ahora,
                        valor_str,
                        valor_float,
                        rastro,
                        concentrador,
                        nombre,
                        fila[0],
                    ),
                )

        conexion.commit()

        if _fallo_bd_reportado:
            logger.info("Conexión y operaciones de base de datos recuperadas.")
            _fallo_bd_reportado = False

        return True

    except Exception:
        if conexion is not None:
            try:
                if conexion.is_connected():
                    conexion.rollback()
            except Exception:
                pass

        if not _fallo_bd_reportado:
            logger.exception(
                "Error guardando lecturas del dispositivo %s.",
                info.get("nombre", "desconocido"),
            )
            _fallo_bd_reportado = True

        return False

    finally:
        if cursor is not None:
            try:
                cursor.close()
            except Exception:
                if not _fallo_bd_reportado:
                    logger.exception("Error al cerrar el cursor.")

        if conexion is not None:
            try:
                db_close(conexion)
            except Exception:
                if not _fallo_bd_reportado:
                    logger.exception("Error al cerrar la conexión.")