#!/usr/bin/env bash
set -euo pipefail

TEST_HOME="$(mktemp -d /tmp/hydrobox-runtime-user.XXXXXX)"
APP_PID=""
cleanup() {
    if [[ -n "$APP_PID" ]] && kill -0 "$APP_PID" 2>/dev/null; then
        kill -KILL "$APP_PID" 2>/dev/null || true
        wait "$APP_PID" 2>/dev/null || true
    fi
    case "$TEST_HOME" in
        /tmp/hydrobox-runtime-user.*) rm -rf -- "$TEST_HOME" ;;
    esac
}
trap cleanup EXIT

export HOME="$TEST_HOME"
export XDG_CONFIG_HOME="$TEST_HOME/.config"
export XDG_STATE_HOME="$TEST_HOME/.local/state"
export QT_QPA_PLATFORM=offscreen

hydrobox-desktop --version | grep -F 'HydroBox Desktop'
PATHS="$(hydrobox-desktop --print-paths)"
echo "$PATHS" | grep -F "config=$TEST_HOME/.config/hydrobox/desktop.env"
echo "$PATHS" | grep -F "logs=$TEST_HOME/.local/state/hydrobox/logs"

hydrobox-desktop >"$TEST_HOME/first.log" 2>&1 &
APP_PID=$!
for _ in 1 2 3 4 5; do
    kill -0 "$APP_PID" 2>/dev/null || {
        cat "$TEST_HOME/first.log" >&2
        echo "La primera instancia terminó durante el arranque." >&2
        exit 1
    }
    sleep 1
done

set +e
timeout --signal=KILL 30s hydrobox-desktop >"$TEST_HOME/second.log" 2>&1
SECOND_STATUS=$?
set -e
if [[ "$SECOND_STATUS" -eq 124 || "$SECOND_STATUS" -eq 137 ]]; then
    cat "$TEST_HOME/second.log" >&2
    echo "La segunda instancia no fue rechazada dentro de 30 segundos." >&2
    exit 1
fi
if [[ "$SECOND_STATUS" -ne 2 ]]; then
    cat "$TEST_HOME/second.log" >&2
    echo "La segunda instancia devolvió $SECOND_STATUS; se esperaba 2." >&2
    exit 1
fi

grep -F "HydroBox Desktop ya está ejecutándose para este usuario." \
    "$TEST_HOME/second.log"
test -d "$TEST_HOME/.local/state/hydrobox/logs"
