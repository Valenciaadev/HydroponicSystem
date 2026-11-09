#!/usr/bin/env bash
set -euo pipefail

usage() {
    echo "Uso: $0 --version <semver> [--profile desktop|jetson] [--arch <deb-arch>] [--output <dir>] [--test-package]" >&2
}

VERSION=""
PROFILE="desktop"
ARCH=""
OUTPUT_DIR=""
TEST_PACKAGE=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        --version) VERSION="${2:-}"; shift 2 ;;
        --profile) PROFILE="${2:-}"; shift 2 ;;
        --arch) ARCH="${2:-}"; shift 2 ;;
        --output) OUTPUT_DIR="${2:-}"; shift 2 ;;
        --test-package) TEST_PACKAGE=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) usage; echo "Argumento desconocido: $1" >&2; exit 2 ;;
    esac
done

if [[ -z "$VERSION" ]] || [[ ! "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+([.+~-][0-9A-Za-z.+~-]+)?$ ]]; then
    usage
    echo "--version debe ser una versión Debian/SemVer explícita." >&2
    exit 2
fi
if [[ "$PROFILE" != "desktop" && "$PROFILE" != "jetson" ]]; then
    echo "--profile debe ser desktop o jetson." >&2
    exit 2
fi

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
OUTPUT_DIR="${OUTPUT_DIR:-$SOURCE_ROOT/dist/linux}"
HOST_ARCH="$(dpkg --print-architecture)"
ARCH="${ARCH:-$HOST_ARCH}"

if [[ "$PROFILE" == "jetson" && ( "$ARCH" != "arm64" || "$HOST_ARCH" != "arm64" ) ]]; then
    echo "El perfil jetson debe construirse nativamente para arm64." >&2
    exit 2
fi
for command in dpkg-deb install python3; do
    command -v "$command" >/dev/null || {
        echo "Falta la herramienta requerida: $command" >&2
        exit 3
    }
done
if [[ "$TEST_PACKAGE" -eq 0 ]]; then
    python3 -m pip --version >/dev/null 2>&1 || {
        echo "Falta pip para ensamblar las dependencias privadas." >&2
        exit 3
    }
fi

WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp}/hydrobox-deb.XXXXXX")"
cleanup() {
    case "$WORK_DIR" in
        "${TMPDIR:-/tmp}"/hydrobox-deb.*) rm -rf -- "$WORK_DIR" ;;
        *) echo "Se omitió cleanup de ruta inesperada: $WORK_DIR" >&2 ;;
    esac
}
trap cleanup EXIT

STAGE="$WORK_DIR/root"
APP_ROOT="$STAGE/usr/lib/hydrobox-desktop"
APP_DIR="$APP_ROOT/app"
VENDOR_DIR="$APP_ROOT/vendor"
DOC_DIR="$STAGE/usr/share/doc/hydrobox-desktop"

install -d "$APP_DIR" "$VENDOR_DIR" "$DOC_DIR" \
    "$STAGE/usr/bin" "$STAGE/usr/share/applications" \
    "$STAGE/usr/share/icons/hicolor/512x512/apps" "$STAGE/DEBIAN"

for path in assets config controllers models services views; do
    cp -a "$SOURCE_ROOT/$path" "$APP_DIR/"
done
# Install the canonical pure module; packaged Desktop does not import Edge.
install -m 0644 "$SOURCE_ROOT/edge/src/hydrobox_edge/domain/schedule_calculator.py" \
    "$APP_DIR/services/schedule_calculator.py"
install -m 0644 "$SOURCE_ROOT/edge/src/hydrobox_edge/camera/local_media_protocol.py" \
    "$APP_DIR/services/camera_local_protocol.py"
install -m 0644 "$SOURCE_ROOT/main.py" "$APP_DIR/main.py"
find "$APP_DIR" -type d -name __pycache__ -prune -exec rm -rf -- {} +
find "$APP_DIR" -type f -name '*.pyc' -delete
rm -f -- "$APP_DIR/models/hardware_thread.py"

install -m 0755 "$SCRIPT_DIR/hydrobox-desktop" "$STAGE/usr/bin/hydrobox-desktop"
install -m 0644 "$SCRIPT_DIR/hydrobox-desktop.desktop" \
    "$STAGE/usr/share/applications/hydrobox-desktop.desktop"
install -m 0644 "$SOURCE_ROOT/assets/img/logo.png" \
    "$STAGE/usr/share/icons/hicolor/512x512/apps/hydrobox-desktop.png"
install -m 0644 "$SCRIPT_DIR/desktop.env.example" "$DOC_DIR/desktop.env.example"
install -m 0644 "$SOURCE_ROOT/README.md" "$DOC_DIR/README.md"
install -m 0644 "$SOURCE_ROOT/requirements/camera-receiver.txt" "$DOC_DIR/camera-receiver.txt"
install -m 0644 "$SOURCE_ROOT/requirements/camera-receiver-linux-aarch64-py310.lock" "$DOC_DIR/camera-receiver-linux-aarch64-py310.lock"
install -m 0644 "$SCRIPT_DIR/verify-camera-runtime.py" "$DOC_DIR/verify-camera-runtime.py"
install -m 0644 "$SOURCE_ROOT/tests/fixtures/camera_local_h264.json" "$DOC_DIR/camera-synthetic-h264.json"
printf '%s\n' "$VERSION" > "$APP_ROOT/VERSION"

if [[ "$TEST_PACKAGE" -eq 0 ]]; then
    if [[ "$PROFILE" == "desktop" ]]; then
        REQUIREMENTS="$SOURCE_ROOT/requirements/linux-package.txt"
    else
        REQUIREMENTS="$SOURCE_ROOT/requirements/jetson.txt"
    fi
    python3 -m pip install \
        --disable-pip-version-check \
        --no-compile \
        --target "$VENDOR_DIR" \
        --requirement "$REQUIREMENTS"
fi

if [[ "$TEST_PACKAGE" -eq 1 ]]; then
    DEPENDS=""
elif [[ "$PROFILE" == "desktop" ]]; then
    DEPENDS="python3 (>= 3.10), python3 (<< 3.12), util-linux, libgl1, libglib2.0-0, libfontconfig1, libfreetype6, libxkbcommon-x11-0, libxcb-xinerama0"
else
    DEPENDS="python3 (>= 3.10), python3 (<< 3.12), util-linux, python3-pyqt5, python3-numpy, python3-matplotlib, python3-reportlab, python3-bcrypt, python3-serial, python3-dateutil"
fi

{
    echo "Package: hydrobox-desktop"
    echo "Version: $VERSION"
    echo "Architecture: $ARCH"
    [[ -z "$DEPENDS" ]] || echo "Depends: $DEPENDS"
    echo "Maintainer: HydroBox Project"
    echo "Section: science"
    echo "Priority: optional"
    echo "Description: Cliente Desktop de HydroBox"
    echo " Aplicación PyQt para monitoreo y operación del sistema hidropónico."
} > "$STAGE/DEBIAN/control"

cat > "$STAGE/DEBIAN/postinst" <<'POSTINST'
#!/usr/bin/env sh
set -e
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database /usr/share/applications || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q /usr/share/icons/hicolor || true
exit 0
POSTINST
chmod 0755 "$STAGE/DEBIAN/postinst"

cat > "$STAGE/DEBIAN/postrm" <<'POSTRM'
#!/usr/bin/env sh
set -e
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database /usr/share/applications || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q /usr/share/icons/hicolor || true
exit 0
POSTRM
chmod 0755 "$STAGE/DEBIAN/postrm"

find "$STAGE" -exec touch -h -d "@${SOURCE_DATE_EPOCH:-0}" {} +
install -d "$OUTPUT_DIR"
PACKAGE_PATH="$OUTPUT_DIR/hydrobox-desktop_${VERSION}_${ARCH}.deb"
dpkg-deb --root-owner-group --build "$STAGE" "$PACKAGE_PATH"
echo "$PACKAGE_PATH"
