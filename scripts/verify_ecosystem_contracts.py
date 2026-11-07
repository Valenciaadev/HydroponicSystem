"""Fail-closed verification of HydroBox contracts mirrored across repositories."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Any


class ContractVerificationError(RuntimeError):
    """Raised when a cross-repository contract cannot be trusted."""


@dataclass(frozen=True)
class ContractMirror:
    name: str
    left_repo: str
    left_path: str
    right_repo: str
    right_path: str


MIRRORS = (
    ContractMirror(
        "Calendar policy omission schema", "desktop", "protocol/automation-policy/v1/contract.schema.json",
        "web", "docs/sync/automation-policy/v1/contract.schema.json",
    ),
    ContractMirror(
        "Calendar policy omission fixtures", "desktop", "protocol/automation-policy/v1/golden_omissions.json",
        "web", "docs/sync/automation-policy/v1/golden_omissions.json",
    ),
    ContractMirror(
        "Timed automation omission schema", "desktop", "protocol/automation-omission/v2/contract.schema.json",
        "web", "docs/sync/automation-omission/v2/contract.schema.json",
    ),
    ContractMirror(
        "Timed automation omission fixtures", "desktop", "protocol/automation-omission/v2/golden_omissions.json",
        "web", "docs/sync/automation-omission/v2/golden_omissions.json",
    ),
    ContractMirror(
        "Timed calendar registration schema", "desktop", "protocol/local-command/v3/contract.schema.json",
        "web", "docs/sync/local-command/v3/contract.schema.json",
    ),
    ContractMirror(
        "Timed calendar registration fixtures", "desktop", "protocol/local-command/v3/golden_registrations.json",
        "web", "docs/sync/local-command/v3/golden_registrations.json",
    ),
    ContractMirror(
        "Sync v2 schema", "desktop", "protocol/sync/v2/contract.schema.json",
        "web", "docs/sync/v2/contract.schema.json",
    ),
    ContractMirror(
        "Sync v2 fixtures", "desktop", "protocol/sync/v2/fixtures/golden_batches.json",
        "web", "docs/sync/v2/golden_batches.json",
    ),
    ContractMirror(
        "Automation feed definitions",
        "desktop", "protocol/automation/v1/golden_definitions.json",
        "web", "docs/sync/automation/v1/golden_definitions.json",
    ),
    ContractMirror(
        "Sync v1 golden batches",
        "desktop",
        "protocol/sync/v1/fixtures/golden_batches.json",
        "web",
        "docs/sync/v1/golden_batches.json",
    ),
    ContractMirror(
        "MQTT v1 golden messages",
        "desktop",
        "protocol/mqtt/v1/fixtures/golden_messages.json",
        "web",
        "docs/mqtt/v1/golden_messages.json",
    ),
    ContractMirror(
        "Local command registration schema",
        "desktop",
        "protocol/local-command/v1/contract.schema.json",
        "web",
        "docs/sync/local-command/v1/contract.schema.json",
    ),
    ContractMirror(
        "Local command registration fixtures",
        "desktop",
        "protocol/local-command/v1/golden_registrations.json",
        "web",
        "docs/sync/local-command/v1/golden_registrations.json",
    ),
    ContractMirror(
        "Calendar command registration schema",
        "desktop", "protocol/local-command/v2/contract.schema.json",
        "web", "docs/sync/local-command/v2/contract.schema.json",
    ),
    ContractMirror(
        "Calendar command registration fixtures",
        "desktop", "protocol/local-command/v2/golden_registrations.json",
        "web", "docs/sync/local-command/v2/golden_registrations.json",
    ),
    ContractMirror(
        "Automation omission schema",
        "desktop", "protocol/automation-omission/v1/contract.schema.json",
        "web", "docs/sync/automation-omission/v1/contract.schema.json",
    ),
    ContractMirror(
        "Automation omission fixtures",
        "desktop", "protocol/automation-omission/v1/golden_omissions.json",
        "web", "docs/sync/automation-omission/v1/golden_omissions.json",
    ),
    ContractMirror(
        "Mobile API v1 operations",
        "web",
        "docs/api/mobile_v1_operations.json",
        "mobile",
        "docs/api/v1/mobile_v1_operations.json",
    ),
    ContractMirror(
        "Control authority schema",
        "desktop", "protocol/control-authority/v1/contract.schema.json",
        "web", "docs/sync/control-authority/v1/contract.schema.json",
    ),
    ContractMirror(
        "Control authority fixtures",
        "desktop", "protocol/control-authority/v1/golden_authority.json",
        "web", "docs/sync/control-authority/v1/golden_authority.json",
    ),
)


def _read_json(path: Path) -> tuple[bytes, Any]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ContractVerificationError(f"Missing contract file: {path}") from exc
    try:
        return raw, json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ContractVerificationError(f"Invalid JSON contract: {path}: {exc}") from exc


def verify_contracts(
    desktop_root: Path,
    web_root: Path,
    mobile_root: Path,
) -> list[str]:
    roots = {
        "desktop": desktop_root.resolve(),
        "web": web_root.resolve(),
        "mobile": mobile_root.resolve(),
    }
    evidence: list[str] = []

    for mirror in MIRRORS:
        left = roots[mirror.left_repo] / mirror.left_path
        right = roots[mirror.right_repo] / mirror.right_path
        left_raw, left_json = _read_json(left)
        right_raw, right_json = _read_json(right)
        if left_json != right_json:
            raise ContractVerificationError(
                f"{mirror.name} differs semantically: {left} != {right}"
            )
        if left_raw != right_raw:
            raise ContractVerificationError(
                f"{mirror.name} is semantically equal but not byte-identical: "
                f"{left} != {right}"
            )
        digest = hashlib.sha256(left_raw).hexdigest()
        evidence.append(f"PASS {mirror.name}: sha256={digest}")

    manifest_path = web_root.resolve() / "docs/api/mobile_v1_operations.json"
    _, manifest = _read_json(manifest_path)
    if not isinstance(manifest, dict):
        raise ContractVerificationError("Mobile API manifest must be a JSON object.")
    if manifest.get("schema") != "hydrobox.mobile-api-consumer.v1":
        raise ContractVerificationError("Unexpected Mobile API consumer schema.")
    if manifest.get("api_version") != "1" or manifest.get("base_path") != "/api/v1":
        raise ContractVerificationError("Mobile API manifest is not scoped to /api/v1.")
    operations = manifest.get("operations")
    if not isinstance(operations, list) or not operations:
        raise ContractVerificationError("Mobile API manifest has no operations.")
    operation_ids = [item.get("id") for item in operations if isinstance(item, dict)]
    if len(operation_ids) != len(operations) or any(not value for value in operation_ids):
        raise ContractVerificationError("Every Mobile API operation requires a non-empty id.")
    if len(operation_ids) != len(set(operation_ids)):
        raise ContractVerificationError("Mobile API operation ids must be unique.")
    evidence.append(f"PASS Mobile API v1 manifest: operations={len(operation_ids)}")
    return evidence


def _parser() -> argparse.ArgumentParser:
    desktop_default = Path(__file__).resolve().parents[1]
    workspace_default = desktop_default.parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--desktop-root", type=Path, default=desktop_default)
    parser.add_argument("--web-root", type=Path, default=workspace_default / "Web")
    parser.add_argument("--mobile-root", type=Path, default=workspace_default / "Mobile")
    return parser


def main() -> int:
    args = _parser().parse_args()
    try:
        evidence = verify_contracts(args.desktop_root, args.web_root, args.mobile_root)
    except ContractVerificationError as exc:
        print(f"FAIL: {exc}")
        return 1
    for line in evidence:
        print(line)
    print("PASS: HydroBox cross-repository contract mirrors are canonical.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
