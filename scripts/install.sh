#!/usr/bin/env bash
set -euo pipefail

usage() {
  printf '%s\n' 'Uso: bash scripts/install.sh [--check]' \
    '  Sin opciones: prepara, prueba y activa AutoMonitor en la Raspberry Pi.' \
    '  --check: prepara y prueba el checkout sin escribir en systemd o /usr/local/bin.'
}

fail() {
  printf 'Error: %s\n' "$*" >&2
  exit 1
}

case "${1:-}" in
  '') check_only=false ;;
  --check) check_only=true ;;
  -h|--help) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac
if (( $# > 1 )); then
  usage >&2
  exit 2
fi

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
cd "$root"
unset AUTOMONITOR_HOME PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1

[[ $EUID != 0 ]] || fail "Ejecuta como usuario normal. El instalador usa sudo para la unidad y el acceso directo."
if ! "$check_only"; then
  [[ $(id -un) == pi && $root == /home/pi/automonitor ]] ||
    fail "Para activar el servicio, ejecuta como pi desde el checkout /home/pi/automonitor."
  command -v systemctl >/dev/null && [[ -d /run/systemd/system ]] ||
    fail "Se necesita un sistema iniciado con systemd."
fi

if [[ ! -e .venv && ! -L .venv ]]; then
  python3 -m venv --system-site-packages .venv
fi
python="$root/.venv/bin/python3"
[[ -x $python && -f .venv/pyvenv.cfg ]] || fail "El entorno .venv existente está incompleto."
"$python" -m pip install --disable-pip-version-check -e .
"$python" -m automonitor.monitor validate
"$python" -m unittest discover -s tests -v
"$check_only" && exit 0

service=automonitor.manager.service
unit="/etc/systemd/system/$service"
launcher=/usr/local/bin/automonitor

sudo -v
unit_state=$(systemctl show "$service" -p LoadState --value)
case "$unit_state" in
  not-found)
    [[ ! -e $unit && ! -L $unit ]] || fail "Ya existe $unit."
    sudo install -m 644 scripts/automonitor.manager.service "$unit"
    ;;
  loaded) ;;
  *) fail "La unidad tiene LoadState=$unit_state. Revisa systemctl status $service." ;;
esac
sudo systemctl daemon-reload

[[ $(systemctl show "$service" -p User --value) == pi ]] ||
  fail "La unidad existente debe ejecutarse como pi."
[[ $(systemctl show "$service" -p WorkingDirectory --value) == "$root" ]] ||
  fail "Revisa WorkingDirectory de la unidad existente."
exec_start=$(systemctl show "$service" -p ExecStart --value)
[[ $exec_start == *"argv[]=$python -m automonitor.manager ;"* ]] ||
  fail "Revisa ExecStart de la unidad existente. Debe usar $python -m automonitor.manager."

if [[ -L $launcher || ( -e $launcher && ! -f $launcher ) ]]; then
  fail "El acceso directo existente requiere revisión: $launcher"
fi
if ! cmp -s scripts/automonitor "$launcher" || [[ ! -x $launcher ]]; then
  if [[ -f $launcher ]]; then
    backup=$(sudo mktemp "$launcher.bak.XXXXXX")
    sudo cp -p -- "$launcher" "$backup"
    printf 'Respaldo del acceso directo: %s\n' "$backup"
  fi
  sudo install -m 755 scripts/automonitor "$launcher"
fi

if ! sudo systemctl restart "$service"; then
  sudo journalctl -u "$service" -n 40 --no-pager >&2
  exit 1
fi
manager_pid=$(systemctl show "$service" -p MainPID --value)
if ! "$python" scripts/check_service.py "$manager_pid" ||
   ! systemctl is-active --quiet "$service" ||
   [[ $(systemctl show "$service" -p MainPID --value) != "$manager_pid" ]]; then
  sudo systemctl status "$service" --no-pager >&2 || true
  sudo journalctl -u "$service" -n 40 --no-pager >&2
  fail "El servicio no superó la comprobación."
fi

sudo systemctl enable "$service"
"$launcher" list
