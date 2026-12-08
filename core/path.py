import os
from pathlib import Path

home = os.environ.get("AUTOMONITOR_HOME")
BASE_DIR = Path(home).expanduser().resolve() if home else Path(__file__).resolve().parent.parent

CONFIG_DIR = BASE_DIR / "config"
LOG_DIR = BASE_DIR / "logs"
APPS_DIR = BASE_DIR / "apps"
SCRIPTS_DIR = BASE_DIR / "scripts"
