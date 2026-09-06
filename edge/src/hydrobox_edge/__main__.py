"""Safe CLI entrypoint for configuration and local-store self checks."""

from __future__ import annotations

import argparse
import asyncio
import json
import signal
import sys

from .bootstrap import bootstrap_resources
from .composition import compose_simulated_runtime
from .config import EdgeConfig
from .domain.errors import EdgeError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hydrobox-edge")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-config", action="store_true", help="validate environment without opening I/O")
    mode.add_argument("--self-test", action="store_true", help="validate config and local store only")
    mode.add_argument(
        "--run", action="store_true",
        help="run only the currently implemented fake/disabled adapters",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = EdgeConfig.from_environment()
        if args.check_config:
            print(json.dumps({"status": "ok", "environment": config.environment.value}))
            return 0
        if args.run:
            try:
                return asyncio.run(run_configured(config))
            except KeyboardInterrupt:
                return 130
        resources = bootstrap_resources(config)
        try:
            snapshot = resources.health.snapshot()
            print(
                json.dumps(
                    {
                        "status": "ok",
                        "store_schema": resources.store.schema_version,
                        "state": snapshot.state.value,
                    }
                )
            )
            return 0
        finally:
            resources.close()
    except EdgeError as error:
        print(f"startup rejected: {type(error).__name__}", file=sys.stderr)
        return 2


async def run_configured(config: EdgeConfig, stop: asyncio.Event | None = None) -> int:
    resources = bootstrap_resources(config)
    try:
        assembly = compose_simulated_runtime(resources)
    except BaseException:
        resources.close()
        raise
    runtime_stop = stop or asyncio.Event()
    if stop is None:
        loop = asyncio.get_running_loop()
        for signal_name in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(signal_name, runtime_stop.set)
            except (NotImplementedError, RuntimeError):
                pass
    await assembly.runtime.run(runtime_stop)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
