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

### Instalación en Raspberry Pi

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

# Redirección de logs (gestionados internamente por logmanager.py)
StandardOutput=null
StandardError=null

Environment=PYTHONUNBUFFERED=1
Environment=PATH=/home/pi/automonitor/.venv/bin:/usr/local/bin:/usr/bin:/bin

# Cierre limpio
TimeoutStopSec=30
KillSignal=SIGINT

# Protecciones de seguridad
NoNewPrivileges=false
PrivateTmp=true

# Protección frente al OOM Killer
OOMScoreAdjust=-1000

[Install]
WantedBy=multi-user.target
```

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
