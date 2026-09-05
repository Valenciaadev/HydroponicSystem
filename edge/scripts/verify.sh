#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "usage: $0 /path/to/python3.10" >&2
  exit 2
fi

python_path="$1"
edge_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
version="$("$python_path" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"

if [[ "$version" != "3.10" && "${HYDROBOX_EDGE_ALLOW_UNSUPPORTED_PYTHON:-0}" != "1" ]]; then
  echo "HydroBox Edge requires CPython 3.10; received $version." >&2
  exit 2
fi
if [[ "$version" != "3.10" ]]; then
  echo "warning: compatibility-only run on Python $version; release baseline remains 3.10" >&2
fi

export PYTHONPATH="$edge_root/src"
"$python_path" -m compileall -q -f "$edge_root/src" "$edge_root/tests"
"$python_path" -m unittest discover -v -s "$edge_root/tests" -t "$edge_root"
