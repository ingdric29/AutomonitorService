"""Check the installed HMI module, its imports and the current session."""

import argparse
import ast
import os
import sys
from importlib.util import find_spec
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "module", nargs="?", default="automonitor.apps.Automonitor.AutomonitorHMIv1"
    )
    args = parser.parse_args()
    try:
        spec = find_spec(args.module)
        if spec is None or spec.origin is None:
            raise ValueError(f"Módulo no encontrado: {args.module}")
        source = Path(spec.origin)
        imports = set()
        for node in ast.walk(ast.parse(source.read_bytes())):
            if isinstance(node, ast.Import):
                imports.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                imports.add(node.module.split(".")[0])
    except (ImportError, OSError, SyntaxError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1

    print(f"Python: {sys.executable}\nHMI: {source}")
    missing = []
    for name in sorted(imports - sys.stdlib_module_names):
        if find_spec(name) is None:
            missing.append(name)
        print(f"{name}: {'ausente' if name in missing else 'disponible'}")
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "XAUTHORITY"):
        print(f"{key}: {os.environ.get(key) or '(sin definir)'}")
    return int(bool(missing))


if __name__ == "__main__":
    raise SystemExit(main())
