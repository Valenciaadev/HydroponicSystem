#!/usr/bin/env sh
set -eu

if [ "$#" -lt 1 ] || [ "$#" -gt 3 ]; then
    echo "usage: install-dev.sh /path/to/python3.10 [venv-path] [wheelhouse-path]" >&2
    exit 2
fi

python_path=$1
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
edge_root=$(CDPATH= cd -- "$script_dir/.." && pwd)
venv_path=${2:-"$edge_root/.venv"}
wheelhouse_path=${3:-}
version=$("$python_path" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
if [ "$version" != "3.10" ]; then
    echo "HydroBox Edge DEV requires CPython 3.10; received $version." >&2
    exit 2
fi
if [ ! -e "$venv_path" ]; then
    "$python_path" -m venv "$venv_path"
fi
venv_python="$venv_path/bin/python"
if [ ! -x "$venv_python" ]; then
    echo "venv path exists but is not a POSIX Python virtual environment" >&2
    exit 2
fi
site_packages=$("$venv_python" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
if [ -n "$wheelhouse_path" ]; then
    "$venv_python" -m pip install --require-hashes \
        -r "$edge_root/requirements/lock-py310-dev.txt" \
        --no-index --find-links "$wheelhouse_path"
else
    "$venv_python" -m pip install --require-hashes \
        -r "$edge_root/requirements/lock-py310-dev.txt"
fi
printf '%s\n' "$edge_root/src" > "$site_packages/hydrobox_edge_dev.pth"
"$venv_python" -m pip check
"$venv_python" -c "import hydrobox_edge; print('HydroBox Edge DEV install OK')"
