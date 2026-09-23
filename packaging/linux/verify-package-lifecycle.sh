#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
    echo "Uso: $0 <paquete-v1.deb> <paquete-v2.deb>" >&2
    exit 2
fi

PACKAGE_V1="$(readlink -f "$1")"
PACKAGE_V2="$(readlink -f "$2")"
TEST_HOME="$(mktemp -d /tmp/hydrobox-package-user.XXXXXX)"
TEST_CONFIG_HOME="$TEST_HOME/.config"
TEST_STATE_HOME="$TEST_HOME/.local/state"
cleanup() {
    dpkg --purge hydrobox-desktop >/dev/null 2>&1 || true
    case "$TEST_HOME" in
        /tmp/hydrobox-package-user.*) rm -rf -- "$TEST_HOME" ;;
    esac
}
trap cleanup EXIT

run_launcher() {
    env \
        -u HYDROBOX_ENV_FILE \
        -u HYDROBOX_LOG_DIR \
        HOME="$TEST_HOME" \
        XDG_CONFIG_HOME="$TEST_CONFIG_HOME" \
        XDG_STATE_HOME="$TEST_STATE_HOME" \
        hydrobox-desktop "$@"
}

dpkg -i "$PACKAGE_V1"
test -x /usr/bin/hydrobox-desktop
test -f /usr/share/applications/hydrobox-desktop.desktop
test -f /usr/share/icons/hicolor/512x512/apps/hydrobox-desktop.png

run_launcher --version | grep -F 'HydroBox Desktop'
PATHS="$(run_launcher --print-paths)"
printf '%s\n' "$PATHS"
echo "$PATHS" | grep -F "config=$TEST_HOME/.config/hydrobox/desktop.env"
echo "$PATHS" | grep -F "logs=$TEST_HOME/.local/state/hydrobox/logs"
test "$(stat -c '%a' "$TEST_HOME/.config/hydrobox/desktop.env")" = "600"
echo '# user-owned-marker' >> "$TEST_HOME/.config/hydrobox/desktop.env"

dpkg -i "$PACKAGE_V2"
grep -F '# user-owned-marker' "$TEST_HOME/.config/hydrobox/desktop.env"
run_launcher --version | grep -F 'HydroBox Desktop'

dpkg --remove hydrobox-desktop
test ! -e /usr/bin/hydrobox-desktop
test ! -e /usr/lib/hydrobox-desktop
test -f "$TEST_HOME/.config/hydrobox/desktop.env"
