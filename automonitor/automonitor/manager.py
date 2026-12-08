#!/usr/bin/env python3

import time
import subprocess
import threading
import signal
import shlex
import os

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

from automonitor.core.config import load_yaml, save_yaml
from automonitor.core.logging import setup_logger
from automonitor.core.path import CONFIG_DIR, APPS_DIR, LOG_DIR
from automonitor.core.utils import get_timestamp

# =========================
# Logger
# =========================
LOG_PATH = LOG_DIR / "apps_manager.log"
logger = setup_logger("apps_manager", LOG_PATH)

# =========================
# Config files
# =========================
APPS_CONFIG = CONFIG_DIR / "apps.yaml"
STATUS_FILE = CONFIG_DIR / "apps_status.yaml"

# =========================
# Globals
# =========================
status_lock = threading.Lock()
ACTIVE_PROCESSES = {}
SHUTDOWN = False
CONFIG_CHANGED = True   # 🔥 clave para eliminar polling

# =========================
# Utils
# =========================
def get_process_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except:
        return False

# =========================
# WATCHDOG (reutilizable)
# =========================
class ConfigWatcher(FileSystemEventHandler):
    def on_modified(self, event):
        global CONFIG_CHANGED

        if event.src_path.endswith("apps.yaml"):
            CONFIG_CHANGED = True
            logger.info("Cambio detectado en apps.yaml")

def start_watcher():
    event_handler = ConfigWatcher()
    observer = Observer()

    observer.schedule(
        event_handler,
        path=str(CONFIG_DIR),
        recursive=False
    )

    observer.start()
    return observer

# =========================
# Status writer
# =========================
def update_status_file(name, updates):
    with status_lock:
        data = load_yaml(STATUS_FILE)

        if not data:
            data = {"programs": []}

        programs = data.get("programs", [])

        current = next((p for p in programs if p.get("name") == name), None)

        if not current:
            current = {"name": name, "status": {}}
            programs.append(current)
            changed = True
        else:
            changed = False

        if "status" not in current:
            current["status"] = {}

        for k, v in updates.items():
            if current["status"].get(k) != v:
                current["status"][k] = v
                changed = True

        if changed:
            save_yaml(STATUS_FILE, data)

# =========================
# Shutdown
# =========================
def shutdown_manager(signum=None, frame=None):
    global SHUTDOWN
    SHUTDOWN = True

    logger.info("Apagando manager...")

    for name, process in list(ACTIVE_PROCESSES.items()):
        try:
            if process and process.poll() is None:
                process.terminate()

                try:
                    process.wait(timeout=5)
                except:
                    process.kill()

            update_status_file(name, {
                "running": False,
                "pid": None
            })

        except Exception as e:
            logger.error(f"Error cerrando {name}: {e}")

# =========================
# Supervisor
# =========================
def program_supervisor(program):
    global CONFIG_CHANGED, SHUTDOWN

    name = program.get("name")
    cwd = program.get("cwd", ".")
    cmd = program.get("cmd")
    restart_delay = program.get("restart_delay", 5)

    process = None
    restart_count = 0
    start_time = None

    full_cwd = APPS_DIR / cwd
    current = program
    config = load_yaml(APPS_CONFIG)

    while not SHUTDOWN:

        # 🔥 SOLO recargar si hubo cambio (NO polling constante)
        # if CONFIG_CHANGED:
            # config = load_yaml(APPS_CONFIG)
            # CONFIG_CHANGED = False

            # current = next((p for p in config.get("programs", [])
                            # if p.get("name") == name), None)

        if CONFIG_CHANGED:
            try:
                config = load_yaml(APPS_CONFIG)
            except Exception as e:
                logger.error(f"Error cargando config: {e}")
                time.sleep(1)
                continue

            new_current = next(
                (p for p in config.get("programs", [])
                 if p.get("name") == name),
                None
            )

            if new_current is not None:
                current = new_current

            #CONFIG_CHANGED = False
            # ⚠️ IMPORTANTE: solo se limpia después de leer config
            try:
                CONFIG_CHANGED = False
            except:
                pass

            if not current:
                logger.error(f"{name} no existe en config")
                time.sleep(5)
                continue
        
        if not current:
            time.sleep(1)
            continue
            
        enabled = current.get("enabled", False)
        restart_flag = current.get("restart", False)

        # =========================
        # STOP
        # =========================
        if not enabled:
            if process and process.poll() is None:
                process.terminate()

                try:
                    process.wait(timeout=5)
                except:
                    process.kill()

                update_status_file(name, {
                    "running": False,
                    "pid": None
                })

                ACTIVE_PROCESSES.pop(name, None)
                process = None

            time.sleep(1)
            continue

        # =========================
        # START
        # =========================
        if process is None and not SHUTDOWN:

            if process and get_process_alive(process.pid):
                time.sleep(2)
                continue

            try:
                if process and process.poll() is None:
                    time.sleep(1)
                    continue
                    
                process = subprocess.Popen(
                shlex.split(cmd),
                cwd=str(full_cwd),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL)
                

                ACTIVE_PROCESSES[name] = process
                start_time = time.time()
                restart_count = 0

                update_status_file(name, {
                    "running": True,
                    "pid": process.pid,
                    "last_start": get_timestamp()
                })

            except Exception as e:
                logger.error(f"Error iniciando {name}: {e}")
                time.sleep(5)
                continue

        # =========================
        # RESTART MANUAL
        # =========================
        if restart_flag:
            if process and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except:
                    process.kill()

            update_status_file(name, {
                "running": False,
                "pid": None
            })

            current["restart"] = False
            save_yaml(APPS_CONFIG, config)

            ACTIVE_PROCESSES.pop(name, None)
            process = None
            time.sleep(1)
            continue

        # =========================
        # CRASH
        # =========================
        if process and process.poll() is not None:
            exit_code = process.poll()

            update_status_file(name, {
                "running": False,
                "pid": None,
                "last_exit_code": exit_code
            })

            ACTIVE_PROCESSES.pop(name, None)
            process = None

            restart_count += 1
            if restart_count > 5:
                time.sleep(30)
                continue

            time.sleep(restart_delay)

        time.sleep(1)

# =========================
# THREAD
# =========================
def start_program_thread(program):
    t = threading.Thread(
        target=program_supervisor,
        args=(program,),
        daemon=True
    )
    t.start()

# =========================
# MAIN
# =========================
def main():
    signal.signal(signal.SIGINT, shutdown_manager)
    signal.signal(signal.SIGTERM, shutdown_manager)

    config = load_yaml(APPS_CONFIG)
    programs = config.get("programs", [])

    if not programs:
        return

    # 🔥 WATCHDOG GLOBAL
    observer = start_watcher()

    for program in programs:
        start_program_thread(program)

    try:
        while not SHUTDOWN:
            time.sleep(1)
    finally:
        observer.stop()
        observer.join()
        shutdown_manager()

if __name__ == "__main__":
    main()