"""Safe entrypoint for the optional camera process.

WHIP remains gated. An explicit local-only profile may compose the existing
capture after role/device configuration. Check/self-test never open media and
this entrypoint never falls back to Desktop capture.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os

from .camera.config import CameraConfig
from .camera.domain import CameraError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hydrobox-edge-camera")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-config", action="store_true")
    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--run-local-preview", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = CameraConfig.from_environment(os.environ)
        if args.run_local_preview:
            from .camera.local_runtime import run_local_camera
            try:
                return asyncio.run(run_local_camera(config))
            except KeyboardInterrupt:
                return 130
        document = {
            "status": "ok",
            "enabled": config.enabled,
            "environment": config.environment.value,
            "adapter": config.adapter,
        }
        if args.self_test:
            document["media"] = "not-opened"
        print(json.dumps(document, separators=(",", ":"), sort_keys=True))
        return 0
    except CameraError as error:
        print(f"startup rejected: {type(error).__name__}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
