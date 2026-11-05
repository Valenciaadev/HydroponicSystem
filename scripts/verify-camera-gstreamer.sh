#!/usr/bin/env bash
# Ubuntu 22.04/system Python 3.10 + GStreamer 1.20; synthetic video only.
set -euo pipefail
desktop_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$desktop_root/edge"
HYDROBOX_GST_TEST_NATIVE=1 PYTHONPATH="$desktop_root/edge/src:$desktop_root" \
  /usr/bin/python3 -m unittest -v tests.unit.test_camera_gstreamer
