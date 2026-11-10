"""Safe CLI entrypoint for configuration and local-store self checks."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import signal
import sys

from .bootstrap import bootstrap_resources
from .composition import compose_simulated_runtime
from .config import EdgeConfig, Environment
from .domain.errors import ConfigurationError, EdgeError
from .observability import diagnostics_document, trace_document


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hydrobox-edge")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-config", action="store_true", help="validate environment without opening I/O")
    mode.add_argument("--self-test", action="store_true", help="validate config and local store only")
    mode.add_argument(
        "--diagnostics",
        action="store_true",
        help="print safe local health and durable counters without opening transports",
    )
    mode.add_argument(
        "--trace-id",
        metavar="AGGREGATE_ID",
        help="print bounded journal metadata for one command or batch identity",
    )
    mode.add_argument(
        "--run", action="store_true",
        help="run only the currently implemented fake/disabled adapters",
    )
    mode.add_argument(
        "--run-local-recovery", action="store_true",
        help="run the existing local recovery service with all transports disabled (preparation only)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=100,
        help="maximum trace events (1-1000; only with --trace-id)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.trace_id is None and args.limit != 100:
            raise ValueError("--limit is only valid with --trace-id")
        config = EdgeConfig.from_environment()
        if args.check_config:
            print(json.dumps({"status": "ok", "environment": config.environment.value}))
            return 0
        if args.run or args.run_local_recovery:
            if args.run_local_recovery:
                validate_local_recovery_profile(config)
            try:
                return asyncio.run(run_configured(config))
            except KeyboardInterrupt:
                return 130
        resources = bootstrap_resources(config)
        try:
            if args.diagnostics:
                print(
                    json.dumps(
                        diagnostics_document(
                            resources.store,
                            resources.health,
                            site_id=config.site_id,
                            device_id=config.device_id,
                        ),
                        separators=(",", ":"),
                        sort_keys=True,
                    )
                )
                return 0
            if args.trace_id is not None:
                print(
                    json.dumps(
                        trace_document(
                            resources.store,
                            args.trace_id,
                            limit=args.limit,
                        ),
                        separators=(",", ":"),
                        sort_keys=True,
                    )
                )
                return 0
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
    except (EdgeError, ValueError) as error:
        print(f"startup rejected: {type(error).__name__}", file=sys.stderr)
        return 2


def validate_local_recovery_profile(config: EdgeConfig) -> None:
    """Admit a preparation service, never physical, fake or central transports.

    This does not relax production configuration or provision a credential. It
    uses the same store/owner/IPC as --run, under a distinct Linux service UID.
    Validation finishes before bootstrap can create/open SQLite.
    """
    if (sys.platform != "linux" or os.geteuid() == 0
            or config.environment not in {Environment.TEST, Environment.DEVELOPMENT}
            or any(value != "disabled" for value in
                   (config.serial_adapter, config.message_bus_adapter, config.central_api_adapter))
            or config.local_read is None or config.local_admin is None
            or os.geteuid() in config.local_read.allowed_uids
            or (config.local_camera_auth is not None
                and config.local_camera_auth.camera_uid == os.geteuid())
            or config.database_path != config.state_dir / "edge.sqlite3"):
        raise ConfigurationError("local recovery preparation profile is not admissible")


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
