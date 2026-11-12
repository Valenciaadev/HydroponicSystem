#!/usr/bin/env bash
# Compile only. Never upload, enumerate ports, provision EEPROM or use devices.
set -euo pipefail
hb_firmware="$(cd "$(dirname "$0")/.." && pwd)"
: "${HB_ARDUINO_CLI:=arduino-cli}"
: "${HB_AVR_SIZE:?Set HB_AVR_SIZE to the pinned AVR toolchain avr-size executable}"
: "${HB_NANO_BUILD_ROOT:?Set HB_NANO_BUILD_ROOT to a NEW disposable build folder}"
if [ -e "$HB_NANO_BUILD_ROOT" ]; then
  echo 'Build folder exists; inspect it rather than deleting or overwriting it.' >&2
  exit 1
fi
mkdir -p "$HB_NANO_BUILD_ROOT"
hb_config_args=()
if [ -n "${HB_ARDUINO_CONFIG_FILE:-}" ]; then
  hb_config_args=(--config-file "$HB_ARDUINO_CONFIG_FILE")
fi
"$HB_ARDUINO_CLI" version > "$HB_NANO_BUILD_ROOT/toolchain-version.txt"
python3 -B "$hb_firmware/tests/prepare_nano_compile_profiles.py" "$HB_NANO_BUILD_ROOT/profiles"
for hb_profile in unconfigured synthetic; do
  for hb_cpu in atmega328 atmega328old; do
    hb_name="$hb_profile-$hb_cpu"
    "$HB_ARDUINO_CLI" "${hb_config_args[@]}" compile --warnings all \
      --fqbn "arduino:avr:nano:cpu=$hb_cpu" \
      --build-path "$HB_NANO_BUILD_ROOT/$hb_name" \
      "$HB_NANO_BUILD_ROOT/profiles/$hb_profile/HydroBoxNano" \
      > "$HB_NANO_BUILD_ROOT/$hb_name.log" 2>&1
    python3 -B "$hb_firmware/tests/verify_nano_size.py" --avr-size "$HB_AVR_SIZE" \
      "$HB_NANO_BUILD_ROOT/$hb_name/HydroBoxNano.ino.elf" \
      | tee "$HB_NANO_BUILD_ROOT/$hb_name-size.json"
  done
done
echo 'NANO_COMPILE_ONLY_OK: four builds; synthetic binaries must NEVER be uploaded.'
