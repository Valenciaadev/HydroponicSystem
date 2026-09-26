"""Safe entrypoint for the optional camera process.

The physical WHIP adapter is composed only by the deployment profile after
JetPack/camera validation. This entrypoint never falls back to Desktop capture.
"""

from __future__ import annotations

import argparse
import json
import os

from .camera.config import CameraConfig
from .camera.domain import CameraConfigurationError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hydrobox-edge-camera")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-config", action="store_true")
    mode.add_argument("--self-test", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = CameraConfig.from_environment(os.environ)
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
    except CameraConfigurationError as error:
        print(f"startup rejected: {type(error).__name__}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
