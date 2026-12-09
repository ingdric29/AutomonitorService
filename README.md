# Sistema AutoMonitor

Sistema de monitoreo, gestión y control de procesos para proyectos de automatización e infraestructura en Raspberry Pi.

---

## 📌 Puntos Clave

* **Organización y centralización:** Estructuración de todos los archivos, scripts y módulos utilizados por AutoMonitor en un único repositorio/entorno de trabajo.
* **Control de características:** Mejora en el proceso de habilitación y deshabilitación dinámica de funcionalidades y aplicaciones.
* **Escalabilidad:** Arquitectura modular diseñada para facilitar la incorporación de nuevas características a futuro.
* **Portabilidad:** Simplificación del proceso de despliegue y migración entre diferentes entornos o servidores.

---

## 📁 Esquema de Directorios y Archivos

```
.
├── apps/                 # Directorio para módulos o aplicaciones independientes
├── config/               # Archivos de configuración general del sistema
├── core/                 # Librerías núcleo con la lógica principal de AutoMonitor
├── logs/                 # Registros de eventos y errores del sistema
├── modules/              # Librerías para la gestión e integración de hardware
├── scripts/              # Scripts de utilidad y administración del sistema
├── device/               # Identidad y estado del equipo
├── logmanager.py         # Módulo de gestión y formato de logs
├── manager.py            # Administrador de servicios, procesos y aplicaciones
├── monitor.py            # CLI y herramienta de monitoreo / recolección de métricas
├── paquetes_apt.txt      # Lista de dependencias del sistema operativo (APT)
├── README.md             # Documentación principal del proyecto
├── requirements.txt      # Dependencias y librerías de Python
└── pyproject.toml        # Configuración global del proyecto y empaquetado Python
```

---

## 🛠️ Instalación y Configuración del Proyecto

### Instalación automática en Raspberry Pi

Si la Raspberry todavía no tiene Git ni el soporte de entornos virtuales:

```bash
sudo apt update
sudo apt install git python3-venv
```

En una instalación nueva, descarga el proyecto como `pi`:

```bash
git clone --branch reorganizacion-raspberry \
  https://github.com/ingdric29/AutomonitorService.git /home/pi/automonitor
cd /home/pi/automonitor
```

En una instalación existente, actualiza primero el checkout en esa ruta. Revisa `config/apps.yaml` antes de activar el servicio. Cada programa habilitado debe tener su ejecutable, módulos y configuración local. La HMI y el driver instalados fuera de Git deben estar disponibles en la Raspberry. El instalador conserva esos archivos y usa los paquetes del sistema Raspberry Pi al crear un entorno nuevo. Si ya existe `.venv`, reutiliza su configuración. Instala las dependencias base de AutoMonitor.

```bash
cd /home/pi/automonitor
bash scripts/install.sh
```

El instalador valida el catálogo y ejecuta las pruebas aisladas antes de activar el servicio. Instala el acceso directo `automonitor`, con respaldo si cambia un archivo anterior. Crea la unidad de `systemd` cuando falta. Si ya existe, conserva su configuración y comprueba el usuario, el directorio de trabajo y el intérprete. Después reinicia el servicio, consulta el Manager y verifica que los programas habilitados mantengan sus PID durante tres segundos. Si esa comprobación pasa, habilita el servicio al arranque y ejecuta `automonitor list`.

Para preparar el entorno y correr las pruebas aisladas antes de una ventana de mantenimiento:

```bash
bash scripts/install.sh --check
```

La comprobación de PID verifica que los procesos arrancaron. Comprueba la HMI directamente en la pantalla. Si falla la comprobación del servicio, el instalador muestra su estado y el diario de `systemd`. Una unidad existente conserva sus ajustes de captura de salida.

### Instalación manual en Raspberry Pi

Coloca el checkout en `/home/pi/automonitor`. Desde esa raíz, crea el entorno virtual e instala el proyecto en modo editable:

```bash
cd /home/pi/automonitor
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -e '.[telemetry]'
python3 -m automonitor.monitor list
```

El extra `telemetry` instala las dependencias de Health Monitor y Shelly. Para usar solo Manager y Monitor, instala con `python3 -m pip install -e .`. Las aplicaciones externas que declares en `config/apps.yaml` pueden tener requisitos propios. Para habilitar la telemetría, restaura el `config/db_config.yaml` de tu Raspberry o crea una copia local de `config/db_config.example.yaml` y ajusta la conexión y los límites de tu instalación. Las listas `requirements.txt` y `paquetes_apt.txt` documentan el entorno original de Raspberry Pi.

Con la instalación editable, AutoMonitor usa `config/`, `apps/` y `logs/` del checkout. Si instalas un wheel, define `AUTOMONITOR_HOME=/home/pi/automonitor` en la sesión y en la unidad para apuntar a la raíz que contiene esos directorios. El wheel contiene el código Python. Prepara los archivos de configuración y los ejecutables externos por separado.

Los comandos de identidad y estado siguen disponibles como `python3 -m automonitor.automonitor init` y `python3 -m automonitor.automonitor update`.

### Actualizar una instalación existente

1. Prueba la versión nueva y su entorno virtual en una copia temporal. Comprueba que `python3 -m automonitor.monitor list` funciona desde fuera del checkout.
2. Conserva la unidad de `systemd` y una copia de la instalación anterior. Respalda el `config/` efectivo, la configuración local de Shelly, las aplicaciones externas y los logs que quieras conservar.
3. Detén el servicio antes de reemplazar el checkout. Si vas a desinstalar el paquete anterior, usa el intérprete con el que se instaló y confirma antes la ubicación con `python3 -m pip show automonitor`. Instala en la ruta definitiva y restaura los archivos locales en sus directorios equivalentes. El estado de procesos debe regenerarse al arrancar el Manager.
4. Actualiza las rutas de la unidad según el ejemplo siguiente. Recarga `systemd`, inicia el servicio y comprueba su estado y los programas esperados. Para revertir, detén el servicio, vuelve a colocar la instalación anterior en su ruta original y restaura su unidad antes de iniciarlo.


---

## Estado de la actualización para Raspberry Pi

En la rama `reorganizacion-raspberry` se completaron estas etapas:

- **Estructura e instalación.** El código, las aplicaciones y la configuración quedan directamente bajo `/home/pi/automonitor`. La instalación editable conserva `python3 -m automonitor.manager`, `python3 -m automonitor.monitor` y el acceso directo `automonitor` si apunta al Python del entorno virtual. La configuración local de MariaDB queda fuera del seguimiento de Git.
- **Manager y Monitor.** La CLI pide al Manager que habilite, detenga, reinicie o termine el proceso que supervisa. El Manager es el único que escribe el estado, publica el YAML de forma atómica, aplica altas, bajas y cambios de configuración y conserva la última configuración válida ante un error. Después de cinco fallos consecutivos aplica una pausa de al menos 30 segundos. La CLI devuelve un código distinto de cero cuando una orden falla.
- **Descendientes y observabilidad.** Cada aplicación arranca en un grupo propio. El Manager señaliza ese grupo al terminar o reiniciar el proceso, incluso si el líder sale antes. El Monitor muestra reintentos, programas deshabilitados, actividad caducada y pérdida de conexión. La CPU se mide a partir de dos muestras sin espera por proceso.
- **Comprobación de actividad.** Shelly puede emitir una señal después de guardar una muestra correctamente. La señal es opcional y el Manager la interpreta solo cuando se configura `heartbeat_timeout`. La HMI local todavía necesita emitir su propia señal si quieres comprobar su actividad desde el Monitor.
- **Pruebas de Cloud.** Se verificaron la instalación editable y su actualización, las cuatro órdenes de control, la recarga de varias aplicaciones y el rechazo de una segunda instancia. Para esta ronda se probó la limpieza de descendientes al salir el padre, al reiniciar, al forzar una terminación, al deshabilitar y al apagar. También se comprobó la caducidad y recuperación de la señal, la tabla y la emisión de Shelly con un guardado simulado. Queda por validar la HMI y el medidor físicos en Raspberry Pi.

### Actualizar el checkout que ya está instalado

Ejecuta como el usuario del servicio. La instalación editable permite aplicar esta actualización descargando el código en el mismo directorio y reiniciando el Manager. Esta actualización conserva `.venv`, su acceso a paquetes de Raspberry Pi y la configuración local. Si Git detecta un conflicto, resuélvelo antes de reiniciar.

```bash
(
  set -eu
  cd /home/pi/automonitor
  SERVICIO=automonitor.manager.service
  RESPALDO=$(mktemp -d "$HOME/automonitor-actualizacion.XXXXXX")
  git rev-parse HEAD > "$RESPALDO/commit-anterior"
  cp -p -- config/apps.yaml "$RESPALDO/apps.yaml"
  printf 'Respaldo: %s\n' "$RESPALDO"

  git fetch origin reorganizacion-raspberry
  git merge --ff-only FETCH_HEAD
  git log -1 --oneline

  .venv/bin/python3 -c 'from automonitor.core.control import request_manager'
  .venv/bin/python3 -m automonitor.monitor list

  sudo systemctl restart "$SERVICIO"
)
```

Verifica el servicio, el estado de las aplicaciones y que la HMI vuelva a mostrarse:

```bash
sudo systemctl status automonitor.manager.service --no-pager
sudo journalctl -u automonitor.manager.service -n 40 --no-pager
cat /home/pi/automonitor/config/apps_status.yaml
```

Tras arrancar, abre `automonitor` sin argumentos como el usuario que ejecuta el servicio. Comprueba que la CPU aparece a partir del segundo refresco. Confirma por separado que la HMI se muestra en pantalla y que las lecturas de Shelly siguen actualizándose. Si habilitas la comprobación de actividad de Shelly, espera a que se guarde una muestra para ver `ACTIVO` en el Monitor.

Si necesitas volver a la revisión anterior, detén el servicio, usa `git switch --detach` con el SHA guardado en `commit-anterior` y vuelve a iniciar el servicio. Si Git detecta cambios locales en conflicto, conserva esos archivos antes de continuar.

---

## ⚙️ Gestor de Aplicaciones (`manager.py`)

`manager.py` es el motor secundario e invisible para el usuario. Se encarga de coordinar y supervisar la ejecución continuada de los programas.

* **Operación:** Consulta el archivo `config/apps.yaml` para obtener el nombre, la ruta y el comando de ejecución de cada programa registrado, y actualiza periódicamente el estado actual de los procesos en `config/apps_status.yaml`.
* **Ejecución manual:** 
  ```bash
  python3 -m automonitor.manager
  ```

### Configuración como Servicio de Systemd

El gestor de aplicaciones se ejecuta como un servicio en segundo plano e inicia automáticamente con el sistema operativo.

#### 1. Creación del archivo de servicio
```bash
sudo nano /etc/systemd/system/automonitor.manager.service
```

#### 2. Declaración de la unidad
```ini
[Unit]
Description=AutoMonitor Manager
After=network-online.target
Wants=network-online.target

StartLimitIntervalSec=300
StartLimitBurst=5

[Service]
Type=simple

User=pi
Group=pi

WorkingDirectory=/home/pi/automonitor
ExecStart=/home/pi/automonitor/.venv/bin/python3 -m automonitor.manager

Restart=on-failure
RestartSec=10

# Prioridad de proceso
Nice=-5

# Registra la salida de los programas supervisados
StandardOutput=journal
StandardError=journal

Environment=PYTHONUNBUFFERED=1
Environment=PATH=/home/pi/automonitor/.venv/bin:/usr/local/bin:/usr/bin:/bin

# Cierre limpio
TimeoutStopSec=30
KillSignal=SIGINT
KillMode=control-group

# Protecciones de seguridad
NoNewPrivileges=false
PrivateTmp=true

# Protección frente al OOM Killer
OOMScoreAdjust=-1000

[Install]
WantedBy=multi-user.target
```

En una unidad existente, conserva las rutas, el usuario y las demás opciones locales. Usa `KillMode=control-group` para que systemd limpie los procesos de la unidad si el Manager falla o se agota el tiempo de apagado. `Restart=on-failure` permite que systemd arranque de nuevo el supervisor.

Para diagnosticar un fallo en la HMI, comprueba que la unidad tenga `StandardOutput=journal` y `StandardError=journal`. Después de recargar y reiniciar la unidad, consulta `sudo journalctl -u automonitor.manager.service -b -n 100 --no-pager`. Los errores de imports, acceso a hardware o inicialización gráfica aparecerán ahí si la aplicación los escribe en su salida.

#### 3. Habilitación y gestión del servicio

Recargar la configuración de `systemd`:
```bash
sudo systemctl daemon-reload
```

Habilitar el servicio para inicio automático:
```bash
sudo systemctl enable automonitor.manager.service
```

Verificar que esté habilitado:
```bash
systemctl is-enabled automonitor.manager.service
```

Iniciar el servicio:
```bash
sudo systemctl start automonitor.manager.service
```

Verificar estado en tiempo real:
```bash
sudo systemctl status automonitor.manager.service
```

---

## 📊 Monitor de Aplicaciones e Interfaz CLI (`monitor.py`)

Ejecuta el Monitor con el mismo usuario Unix y la misma configuración que el Manager. El Manager recibe las órdenes por un socket local en `config/`. El Monitor interactivo muestra el estado del Manager activo y `list` lee el catálogo aunque el servicio esté detenido. Los comandos de control indican su resultado y devuelven un código distinto de cero si fallan.

`kill` termina el proceso supervisado. Si el programa sigue habilitado, el Manager puede volver a iniciarlo. Usa `disable` para dejarlo detenido. El estado indica que el proceso existe. Para saber si la aplicación presta su función, comprueba sus propios indicadores.

El Monitor muestra programas deshabilitados, en espera de reintento y en ejecución, junto con la última incidencia conocida. La CPU se calcula con dos muestras sucesivas, sin una espera por cada PID. La primera muestra queda sin porcentaje.

#### Códigos de salida

El código que devuelve el comando `automonitor` se consulta con `echo $?` inmediatamente después de ejecutarlo.

| Código de la CLI | Significado |
| --- | --- |
| `0` | La consulta o la orden se completó. También se usa al salir normalmente de la vista interactiva o al mostrar la ayuda. |
| `1` | Fallo en la consulta u orden. Puede indicar un programa desconocido, un Manager inaccesible o un error al iniciar el proceso. La CLI muestra el motivo cuando está disponible. |
| `2` | Uso incorrecto de la CLI, como un subcomando desconocido o un argumento obligatorio omitido. |

La columna **Salida / error** y el campo `last_exit_code` de `config/apps_status.yaml` muestran el resultado de la última ejecución del programa hijo. El valor puede pertenecer a la ejecución anterior si actualmente se muestra otro PID.

| Código del hijo | Significado |
| --- | --- |
| Sin valor | El Manager todavía no ha registrado una salida del programa. Si falló el arranque, revisa el mensaje de error. |
| `0` | El programa terminó normalmente. Si sigue habilitado, el Manager puede volver a iniciarlo según su política de reintentos. |
| Positivo distinto de `0` | Código devuelto por la aplicación. Por ejemplo, `1` puede indicar un error general. Consulta la salida de esa aplicación para conocer la causa. |
| `-15` | El programa terminó por `SIGTERM`, habitual al detenerlo o reiniciarlo. |
| `-9` | El programa terminó por `SIGKILL`, usado en una terminación forzada. |
| Otro negativo | Terminación por señal. El valor absoluto es el número de señal de Linux. |

#### Comprobación de actividad por aplicación

Agrega `heartbeat_timeout: 120` a la entrada de Shelly en tu `config/apps.yaml` local si usas el intervalo de muestreo predeterminado. Si lo cambiaste, elige un límite mayor que el intervalo y que el tiempo habitual de lectura y guardado. Shelly actualiza su indicador después de guardar una muestra con éxito.

El Monitor muestra `ESPERANDO SEÑAL` hasta recibir la primera actualización, `ACTIVO` al recibir actividad reciente y `SIN ACTIVIDAD` cuando vence el plazo. La señal sirve para diagnosticar y no provoca reinicios. Sin ese parámetro, `RUNNING` sigue indicando únicamente que el proceso está vivo.

Para que una HMI local use este mecanismo, su código debe actualizar el archivo indicado por `AUTOMONITOR_HEARTBEAT` solo después de inicializar la pantalla y mientras el ciclo gráfico siga funcionando. La HMI instalada localmente requiere esa integración antes de activar el parámetro para ella.


`monitor.py` es la herramienta de depuración, monitoreo y control en línea de comandos (CLI). Permite supervisar en tiempo real el consumo de CPU, memoria RAM, hora de inicio y tiempo de ejecución (*uptime*) de cada aplicación, así como enviar órdenes al gestor.

### Comandos de uso

* **Ejecutar el monitor interactivo / CLI:**
  ```bash
  python3 -m automonitor.monitor
  ```

* **Desplegar el menú de ayuda:**
  ```bash
  python3 -m automonitor.monitor -h
  ```

### Estructura de comandos del CLI

```text
usage: automonitor [-h] {list,kill,enable,disable,restart} ...

Sistema de monitoreo y administración de AutoMonitor.

positional arguments:
  {list,kill,enable,disable,restart}
    list        Muestra los programas configurados en apps.yaml.
    kill        Termina forzosamente el proceso asociado a un programa.
    enable      Habilita un programa.
    disable     Deshabilita un programa (el manager detendrá el proceso).
    restart     Solicita al manager el reinicio de un programa.

options:
  -h, --help    Muestra este mensaje de ayuda y sale.
```

---

## 🚀 Acceso Directo Global (`automonitor`)

Para simplificar la interacción y evitar escribir el comando extenso `python3 -m automonitor.monitor`, se configura un enlace ejecutable en el `PATH` del sistema.

### Configuración del ejecutable global

1. Crear/editar el archivo ejecutable en `/usr/local/bin/`:
   ```bash
   sudo nano /usr/local/bin/automonitor
   ```

2. Agregar el siguiente script bash:
   ```bash
   #!/bin/bash
   exec /home/pi/automonitor/.venv/bin/python3 -m automonitor.monitor "$@"
   ```

3. Otorgar permisos de ejecución:
   ```bash
   sudo chmod +x /usr/local/bin/automonitor
   ```

A partir de este punto, puedes administrar el sistema desde cualquier ubicación en la terminal ejecutando simplemente:
```bash
automonitor list
automonitor restart <nombre_app>
```

## Reporte de mejoras por etapa

### 1. Apagado y recuperación bajo systemd

El Manager envía la señal de cierre a todos los grupos activos antes de esperar. Comparte el plazo de gracia y, si hace falta, fuerza el cierre de los grupos pendientes antes de recogerlos. La unidad debe conservar `KillMode=control-group` y `Restart=on-failure` para recuperar una caída abrupta. Falta comprobar ese escenario con la unidad y el hardware de la Raspberry.

### 2. Diagnóstico de la HMI local

`scripts/check_hmi.py` localiza el módulo de la HMI sin ejecutar su entrada, muestra los imports de primer nivel visibles para el intérprete y las variables gráficas de la sesión desde la que se ejecuta. Incluye imports opcionales o condicionales que aparezcan en el archivo. La unidad puede tener un entorno distinto al de la terminal. Usa el diario de la unidad para confirmar errores reales de importación y arranque. La validación de pantalla y la integración de actividad requieren la HMI local de la Raspberry.

### 3. Órdenes largas y estado del Monitor

El Manager acepta una orden de control por vez, devuelve un identificador y mantiene el estado consultable mientras la ejecuta. La vista indica cuándo el Manager está ocupado. La CLI espera el resultado y devuelve error si la orden falla. Si pierde la comunicación después de la aceptación, informa que el resultado quedó sin confirmar. Una consulta de estado durante una orden muestra la última instantánea publicada.

### 4. Validación del catálogo y conflictos de escritura

`automonitor validate [ruta]` comprueba la estructura del YAML y los campos de cada programa antes de aplicarlo. Usa el mismo validador del Manager y funciona con el servicio detenido. No arranca ejecutables ni verifica sus dependencias. Antes de reemplazar el YAML, el Manager compara su contenido con la versión leída. Si detecta una edición intermedia, rechaza la escritura. Una edición manual externa aún puede coincidir con la última operación de reemplazo, así que evita editar el catálogo mientras se envían órdenes de habilitación o deshabilitación.

### 5. Pruebas de regresión

La suite usa catálogos temporales y procesos de prueba. Cubre códigos de salida, validación sin servicio, recarga con configuración inválida, altas y bajas, control de procesos, espera tras caídas repetidas y disponibilidad del estado mientras se reinicia un grupo. No usa los dispositivos ni los servicios de la instalación real.

### 6. Separación interna del Monitor

`monitor.py` contiene los comandos y sus códigos de salida. La vista interactiva, el muestreo de procesos y el protocolo local tienen módulos separados. Se conserva `automonitor` y la invocación `python3 -m automonitor.monitor`. Si una orden quedó sin resultado confirmado, `automonitor operation ID` permite consultar su estado mientras el Manager conserve ese resultado.

### Pruebas al terminar las etapas

Ejecuta las pruebas aisladas como el usuario que tiene el entorno virtual instalado:

```bash
cd /home/pi/automonitor
.venv/bin/python3 -m unittest discover -s tests -v
.venv/bin/python3 -m automonitor.monitor validate
.venv/bin/python3 scripts/check_hmi.py
```

En una ventana de mantenimiento, comprueba la unidad con `systemctl show automonitor.manager.service -p Restart -p KillMode -p MainPID -p StandardOutput -p StandardError`. Debe usar `Restart=on-failure` y `KillMode=control-group` antes de la prueba de caída. Reinicia primero de forma normal y comprueba los PID nuevos, usando `systemctl status`, `journalctl` y el Monitor. Después puedes simular la caída del proceso principal con `sudo systemctl kill --kill-whom=main --signal=SIGKILL automonitor.manager.service`. Espera el plazo de reinicio de la unidad y verifica que cambió el PID del Manager y que los PID hijos anteriores ya no están activos. Comprueba físicamente que la HMI vuelve a mostrar su pantalla.
