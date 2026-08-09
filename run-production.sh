#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(
    cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
    pwd
)"

cd "$ROOT_DIR"

PYTHON="$ROOT_DIR/.venv/bin/python"

if [[ ! -x "$PYTHON" ]]; then
    echo "ERROR: no existe el entorno virtual en:"
    echo "  $ROOT_DIR/.venv"
    exit 1
fi

# ----------------------------------------------------------
# Plataforma
# ----------------------------------------------------------

if [[ -f /etc/nv_tegra_release ]]; then
    export JETSON_MODEL_NAME="${JETSON_MODEL_NAME:-JETSON_ORIN_NANO}"
    HYDROBOX_PLATFORM="jetson"
else
    unset JETSON_MODEL_NAME 2>/dev/null || true
    HYDROBOX_PLATFORM="linux"
fi

# ----------------------------------------------------------
# Runtime HydroponicSystem
# ----------------------------------------------------------

export HYDROBOX_MODE=production

# Hardware OFF por defecto.
#
# Para habilitarlo explícitamente:
#
#   HYDROBOX_HARDWARE_ENABLED=1 ./run-production.sh
#
# config/runtime.py realizará además la comprobación real
# de que el sistema sea una NVIDIA Jetson.
export HYDROBOX_HARDWARE_ENABLED="${HYDROBOX_HARDWARE_ENABLED:-0}"

echo "🚀 Launcher: production"
echo "🖥️ Plataforma: $HYDROBOX_PLATFORM"
echo "📷 Cámara: ${HYDROBOX_CAMERA_ENABLED:-auto}"
echo "🔧 Hardware solicitado: $HYDROBOX_HARDWARE_ENABLED"

exec "$PYTHON" main.py
