import mysql.connector
from time import time

from automonitor.core.path import CONFIG_DIR
from automonitor.core.config import load_yaml

DBCONFIG_PATH = CONFIG_DIR / "db_config.yaml"


# ===========================================
# Conexión
# ===========================================

def db_conn():
    config_yaml = load_yaml(DBCONFIG_PATH)

    conexion = mysql.connector.connect(
        **config_yaml["mysql"]
    )

    return conexion, config_yaml["nombre_bd"]


def db_close(conexion):

    if conexion and conexion.is_connected():
        conexion.close()


# ===========================================
# Funciones genéricas
# ===========================================

def execute_query(conexion, query, params=None, commit=False):

    cursor = conexion.cursor()

    try:

        cursor.execute(query, params or ())

        if commit:
            conexion.commit()

    finally:

        cursor.close()


def fetch_query(conexion, query, params=None, one=False):

    cursor = conexion.cursor()

    try:

        cursor.execute(query, params or ())

        if one:
            return cursor.fetchone()

        return cursor.fetchall()

    finally:

        cursor.close()


def execute_many(conexion, query, params):

    cursor = conexion.cursor()

    try:

        cursor.executemany(query, params)
        conexion.commit()

    finally:

        cursor.close()


# ===========================================
# Herramientas de análisis
# ===========================================

def get_db_size(conexion, nombre_bd):

    query = f"""
        SELECT SUM(data_length + index_length)
        FROM information_schema.tables
        WHERE table_schema='{nombre_bd}'
    """

    resultado = fetch_query(conexion, query, one=True)

    size = resultado[0] if resultado else 0

    return round(size / (1024 * 1024), 2)


def get_tables_size(conexion, nombre_bd):

    query = f"""
        SELECT
            table_name,
            (data_length + index_length)
        FROM information_schema.tables
        WHERE table_schema='{nombre_bd}'
    """

    resultados = fetch_query(conexion, query)

    return [
        (tabla, round(size / (1024 * 1024), 2))
        for tabla, size in resultados
    ]


def measure_query_time(conexion, query):

    inicio = time()

    fetch_query(conexion, query)

    return round(time() - inicio, 4)