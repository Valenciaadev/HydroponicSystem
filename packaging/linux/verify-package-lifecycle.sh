#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
    echo "Uso: $0 <paquete-v1.deb> <paquete-v2.deb>" >&2
    exit 2
fi

PACKAGE_V1="$(readlink -f "$1")"
PACKAGE_V2="$(readlink -f "$2")"
TEST_HOME="$(mktemp -d /tmp/hydrobox-package-user.XXXXXX)"
cleanup() {
    dpkg --purge hydrobox-desktop >/dev/null 2>&1 || true
    case "$TEST_HOME" in
        /tmp/hydrobox-package-user.*) rm -rf -- "$TEST_HOME" ;;
    esac
}
trap cleanup EXIT

dpkg -i "$PACKAGE_V1"
test -x /usr/bin/hydrobox-desktop
test -f /usr/share/applications/hydrobox-desktop.desktop
test -f /usr/share/icons/hicolor/512x512/apps/hydrobox-desktop.png

HOME="$TEST_HOME" hydrobox-desktop --version | grep -F 'HydroBox Desktop'
PATHS="$(HOME="$TEST_HOME" hydrobox-desktop --print-paths)"
echo "$PATHS" | grep -F "config=$TEST_HOME/.config/hydrobox/desktop.env"
echo "$PATHS" | grep -F "logs=$TEST_HOME/.local/state/hydrobox/logs"
test "$(stat -c '%a' "$TEST_HOME/.config/hydrobox/desktop.env")" = "600"
echo '# user-owned-marker' >> "$TEST_HOME/.config/hydrobox/desktop.env"

dpkg -i "$PACKAGE_V2"
grep -F '# user-owned-marker' "$TEST_HOME/.config/hydrobox/desktop.env"
HOME="$TEST_HOME" hydrobox-desktop --version | grep -F 'HydroBox Desktop'

dpkg --remove hydrobox-desktop
test ! -e /usr/bin/hydrobox-desktop
test ! -e /usr/lib/hydrobox-desktop
test -f "$TEST_HOME/.config/hydrobox/desktop.env"
