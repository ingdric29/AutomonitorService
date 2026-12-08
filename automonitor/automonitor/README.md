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
├── automonitor.py        # Punto de entrada principal / ejecutable del sistema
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

### 1. Configuración de `pyproject.toml`
Asegúrate de tener la declaración adecuada en el archivo `/home/pi/automonitor/pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=61.0"]
build-backend = "setuptools.build_meta"

[project]
name = "automonitor"
version = "1.0.0"
description = "AutoMonitor"
requires-python = ">=3.9"

[tool.setuptools.packages.find]
where = ["."]
```

### 2. Instalación en modo editable
Ejecuta la instalación desde el directorio raíz del proyecto:

```bash
pip3 install -e . --break-system-packages
```
> **Nota:** La bandera `-e` (editable) permite aplicar cambios en el código en tiempo real sin necesidad de reinstalar el paquete.

### 3. Verificación de la instalación
Comprueba que el paquete se haya registrado correctamente:

```bash
pip3 show automonitor
```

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
ExecStart=/usr/bin/python3 -m automonitor.manager

Restart=on-failure
RestartSec=10

# Prioridad de proceso
Nice=-5

# Redirección de logs (gestionados internamente por logmanager.py)
StandardOutput=null
StandardError=null

Environment=PYTHONUNBUFFERED=1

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
   exec python3 -m automonitor.monitor "$@"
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
