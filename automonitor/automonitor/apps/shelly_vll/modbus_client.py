
import time
from pymodbus.client import ModbusTcpClient


class ModbusHandler:
    def __init__(self, ip, port, unit_id):
        self.ip = ip
        self.port = port
        self.unit_id = unit_id

        self.client = ModbusTcpClient(
            host=self.ip,
            port=self.port,
            timeout=3
        )

    def conectar(self, reintentos=5):
        intentos = 0

        while not self.client.connect():
            intentos += 1

            print(
                f"Intento {intentos}/{reintentos} "
                f"fallido en {self.ip}..."
            )

            if intentos >= reintentos:
                print("Esperando 5 segundos antes de reintentar...")
                time.sleep(5)
                intentos = 0

        print(f"Conectado a {self.ip}:{self.port}")

    def esta_conectado(self):
        return self.client.is_socket_open()

    def leer_floats(self, mapa_registros):
        """
        Lee registros Modbus de entrada y devuelve floats de 32 bits.

        mapa_registros:
            Lista de direcciones iniciales de cada float.

        Orden de palabras:
            little, equivalente al wordorder LITTLE de la
            implementación anterior.

        Retorna:
            Lista de floats si la lectura es correcta.
            None si ocurre un error.
        """

        if not mapa_registros:
            return []

        # Normalizar las direcciones para calcular el bloque de lectura.
        registros = list(mapa_registros)

        if any(not isinstance(reg, int) or reg < 0 for reg in registros):
            print("Error Modbus: direcciones de registro inválidas.")
            return None

        start = min(registros)
        end = max(registros) + 1
        count = end - start + 1

        try:
            rr = self.client.read_input_registers(
                address=start,
                count=count,
                device_id=self.unit_id
            )

            if rr.isError():
                print(f"Error leyendo registros Modbus: {rr}")
                return None

            # Verificar que la respuesta contiene todos los registros.
            if len(rr.registers) < count:
                print(
                    "Error Modbus: respuesta incompleta. "
                    f"Esperados: {count}, recibidos: {len(rr.registers)}"
                )
                return None

            valores = []

            for reg_base in registros:
                idx = reg_base - start
                par_regs = rr.registers[idx:idx + 2]

                if len(par_regs) != 2:
                    print(
                        f"Error Modbus: faltan registros "
                        f"para el float en {reg_base}."
                    )
                    return None

                valor = self.client.convert_from_registers(
                    par_regs,
                    data_type=self.client.DATATYPE.FLOAT32,
                    word_order="little"
                )

                valores.append(valor)

            return valores

        except Exception as e:
            print(f"Error Modbus: {e}")
            return None

    def cerrar(self):
        self.client.close()
