import json
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.verify_ecosystem_contracts import (
    ContractVerificationError,
    MIRRORS,
    verify_contracts,
)


class EcosystemContractTests(unittest.TestCase):
    def test_default_mobile_ci_pin_matches_the_pinned_web_consumer_contract(self):
        desktop = Path(__file__).resolve().parents[1]
        workflow = (desktop / ".github/workflows/ecosystem-integration.yml").read_text(encoding="utf-8")
        contracts = []
        for repo, path in (("web", "docs/api/mobile_v1_operations.json"),
                           ("mobile", "docs/api/v1/mobile_v1_operations.json")):
            match = re.search(r"inputs\." + repo + r"_ref\s*\|\|\s*'([0-9a-f]{40})'", workflow)
            self.assertIsNotNone(match, repo + " CI must keep an explicit immutable commit pin.")
            checkout = desktop.parent / repo.capitalize()
            if not (checkout / path).is_file():
                self.skipTest("Pinned consumer contract check requires both sibling checkouts.")
            result = subprocess.run(
                ["git", "-C", str(checkout), "show", match.group(1) + ":" + path],
                capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, "The pinned " + repo + " contract must be available.")
            contracts.append(result.stdout)
        self.assertEqual(contracts[0], contracts[1], "Pinned Mobile and Web must agree byte for byte.")

    def test_default_web_ci_pin_contains_current_desktop_consumer_contracts(self):
        desktop = Path(__file__).resolve().parents[1]
        workflow = (desktop / ".github/workflows/ecosystem-integration.yml").read_text(encoding="utf-8")
        match = re.search(r"inputs\.web_ref\s*\|\|\s*'([0-9a-f]{40})'", workflow)
        self.assertIsNotNone(match, "Web CI must keep an explicit immutable commit pin.")
        web = desktop.parent / "Web"
        if not (web / "docs/api/openapi.json").is_file():
            self.skipTest("Pinned Web manifest check requires the sibling Web checkout.")
        result = subprocess.run(
            ["git", "-C", str(web), "show", match.group(1) + ":docs/api/openapi.json"],
            capture_output=True, text=True, encoding="utf-8", timeout=10,
        )
        self.assertEqual(result.returncode, 0, "The pinned Web contract must be available in the checkout.")
        manifest = json.loads(result.stdout)
        prefix = "/api/v1/sites/{site_key}/"
        for route, methods in (("camera-sessions", ("post",)),
                               ("camera-sessions/{session_uuid}", ("delete",)),
                               ("users", ("get", "post")),
                               ("users/{user_uuid}", ("get", "patch", "delete")),
                               ("users/{user_uuid}/password", ("put",)),
                               ("profile", ("get", "patch")),
                               ("profile/password", ("put",)),
                               ("telemetry/summary", ("get",)),
                               ("smart-rules", ("get", "post"))):
            self.assertTrue(prefix + route in manifest["paths"], "Pinned Web predates Desktop route: " + route)
            for method in methods:
                self.assertIn(method, manifest["paths"][prefix + route])
        parameters = manifest["paths"][prefix + "automation-executions"]["get"]["parameters"]
        rule_filter = next(item for item in parameters if item.get("name") == "rule_uuid")
        self.assertFalse(rule_filter["required"])
        self.assertIn("CameraSession", manifest["components"]["schemas"])

    def test_default_web_ci_pin_matches_policy_omission_contract(self):
        desktop = Path(__file__).resolve().parents[1]
        web = desktop.parent / "Web"
        if not (web / "docs/api/openapi.json").is_file():
            self.skipTest("Pinned policy contract requires sibling Web checkout.")
        workflow = (desktop / ".github/workflows/ecosystem-integration.yml").read_text(encoding="utf-8")
        match = re.search(r"inputs\.web_ref\s*\|\|\s*'([0-9a-f]{40})'", workflow)
        self.assertIsNotNone(match)
        for name in ("contract.schema.json", "golden_omissions.json"):
            result = subprocess.run(
                ["git", "-C", str(web), "show", match.group(1) + ":docs/sync/automation-policy/v1/" + name],
                capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, "Pinned Web predates policy omission history.")
            self.assertEqual(result.stdout, (desktop / "protocol/automation-policy/v1" / name).read_bytes())

    def test_ci_covers_edge_and_boots_web_as_testing(self):
        workflow = (
            Path(__file__).resolve().parents[1]
            / ".github"
            / "workflows"
            / "ecosystem-integration.yml"
        ).read_text(encoding="utf-8")

        self.assertIn('      - "edge/**"', workflow)
        self.assertIn("    env:\n      APP_ENV: testing", workflow)

    def test_default_web_ci_pin_matches_local_registration_contract(self):
        desktop = Path(__file__).resolve().parents[1]
        web = desktop.parent / "Web"
        if not (web / "docs/api/openapi.json").is_file():
            self.skipTest("Pinned local contract check requires the sibling Web checkout.")
        workflow = (desktop / ".github/workflows/ecosystem-integration.yml").read_text(encoding="utf-8")
        match = re.search(r"inputs\.web_ref\s*\|\|\s*'([0-9a-f]{40})'", workflow)
        self.assertIsNotNone(match)
        for name in ("contract.schema.json", "golden_registrations.json"):
            result = subprocess.run(
                ["git", "-C", str(web), "show", match.group(1) + ":docs/sync/local-command/v1/" + name],
                capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, "Pinned Web predates the local command contract.")
            self.assertEqual(result.stdout, (desktop / "protocol/local-command/v1" / name).read_bytes())

    def test_default_web_ci_pin_matches_calendar_registration_contract(self):
        desktop = Path(__file__).resolve().parents[1]
        web = desktop.parent / "Web"
        workflow = (desktop / ".github/workflows/ecosystem-integration.yml").read_text(encoding="utf-8")
        match = re.search(r"inputs\.web_ref\s*\|\|\s*'([0-9a-f]{40})'", workflow)
        self.assertIsNotNone(match)
        for name in ("contract.schema.json", "golden_registrations.json"):
            result = subprocess.run(
                ["git", "-C", str(web), "show", match.group(1) + ":docs/sync/local-command/v2/" + name],
                capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, "Pinned Web predates calendar intent facts.")
            self.assertEqual(result.stdout, (desktop / "protocol/local-command/v2" / name).read_bytes())

    def test_default_web_ci_pin_accepts_calendar_registration_on_existing_endpoint(self):
        desktop = Path(__file__).resolve().parents[1]
        web = desktop.parent / "Web"
        if not (web / "docs/api/openapi.json").is_file():
            self.skipTest("Pinned receiver check requires the sibling Web checkout.")
        workflow = (desktop / ".github/workflows/ecosystem-integration.yml").read_text(encoding="utf-8")
        match = re.search(r"inputs\.web_ref\s*\|\|\s*'([0-9a-f]{40})'", workflow)
        self.assertIsNotNone(match)
        result = subprocess.run(
            ["git", "-C", str(web), "show", match.group(1) + ":docs/api/openapi.json"],
            capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0)
        operation = json.loads(result.stdout)["paths"]["/api/v1/sites/{site_key}/sync/local-commands"]["post"]
        schema = operation["requestBody"]["content"]["application/json"]["schema"]
        self.assertEqual(schema["oneOf"], [
            {"$ref": "../sync/local-command/v1/contract.schema.json#/$defs/registration"},
            {"$ref": "../sync/local-command/v2/contract.schema.json#/$defs/registration"},
            {"$ref": "../sync/local-command/v3/contract.schema.json#/$defs/registration"},
        ])
        self.assertEqual(operation["security"], [{"edgeBearer": []}])
        self.assertEqual(operation["x-required-scopes"], ["sync:write"])

    def test_default_web_ci_pin_accepts_explicit_sync_v2_omission_history(self):
        desktop = Path(__file__).resolve().parents[1]
        web = desktop.parent / "Web"
        if not (web / "docs/api/openapi.json").is_file():
            self.skipTest("Pinned receiver check requires the sibling Web checkout.")
        workflow = (desktop / ".github/workflows/ecosystem-integration.yml").read_text(encoding="utf-8")
        match = re.search(r"inputs\.web_ref\s*\|\|\s*'([0-9a-f]{40})'", workflow)
        self.assertIsNotNone(match)
        result = subprocess.run(
            ["git", "-C", str(web), "show", match.group(1) + ":docs/api/openapi.json"],
            capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0)
        operation = json.loads(result.stdout)["paths"]["/api/v1/sites/{site_key}/sync/events"]["post"]
        self.assertEqual(operation["requestBody"]["content"]["application/json"]["schema"]["oneOf"], [
            {"$ref": "#/components/schemas/SyncEventBatch"},
            {"$ref": "../sync/v2/contract.schema.json"},
        ])
        self.assertEqual(operation["security"], [{"edgeBearer": []}])
        self.assertEqual(operation["x-required-scopes"], ["sync:write"])
        for name, relative in (("contract.schema.json", "contract.schema.json"),
                               ("golden_batches.json", "fixtures/golden_batches.json")):
            result = subprocess.run(
                ["git", "-C", str(web), "show", match.group(1) + ":docs/sync/v2/" + name],
                capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout, (desktop / "protocol/sync/v2" / relative).read_bytes())

    def test_default_web_ci_pin_matches_timed_calendar_registration_contract(self):
        desktop = Path(__file__).resolve().parents[1]
        web = desktop.parent / "Web"
        if not (web / "docs/api/openapi.json").is_file():
            self.skipTest("Pinned timed receiver check requires the sibling Web checkout.")
        workflow = (desktop / ".github/workflows/ecosystem-integration.yml").read_text(encoding="utf-8")
        match = re.search(r"inputs\.web_ref\s*\|\|\s*'([0-9a-f]{40})'", workflow)
        self.assertIsNotNone(match)
        for name in ("contract.schema.json", "golden_registrations.json"):
            result = subprocess.run(
                ["git", "-C", str(web), "show", match.group(1) + ":docs/sync/local-command/v3/" + name],
                capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, "Pinned Web predates the timed fact receiver.")
            self.assertEqual(result.stdout, (desktop / "protocol/local-command/v3" / name).read_bytes())

    def test_default_web_ci_pin_contains_prepared_omission_contract(self):
        desktop = Path(__file__).resolve().parents[1]
        web = desktop.parent / "Web"
        if not (web / "docs/api/openapi.json").is_file():
            self.skipTest("Pinned omission contract requires the sibling Web checkout.")
        workflow = (desktop / ".github/workflows/ecosystem-integration.yml").read_text(encoding="utf-8")
        match = re.search(r"inputs\.web_ref\s*\|\|\s*'([0-9a-f]{40})'", workflow)
        self.assertIsNotNone(match)
        for name in ("contract.schema.json", "golden_omissions.json"):
            result = subprocess.run(
                ["git", "-C", str(web), "show", match.group(1) + ":docs/sync/automation-omission/v1/" + name],
                capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, "Pinned Web predates the prepared logical omission contract.")
            self.assertEqual(result.stdout, (desktop / "protocol/automation-omission/v1" / name).read_bytes())

    def test_default_web_ci_pin_matches_automation_feed_contract(self):
        desktop = Path(__file__).resolve().parents[1]
        web = desktop.parent / "Web"
        if not (web / "docs/api/openapi.json").is_file():
            self.skipTest("Pinned Automation contract requires the sibling Web checkout.")
        workflow = (desktop / ".github/workflows/ecosystem-integration.yml").read_text(encoding="utf-8")
        match = re.search(r"inputs\.web_ref\s*\|\|\s*'([0-9a-f]{40})'", workflow)
        self.assertIsNotNone(match)
        result = subprocess.run(["git", "-C", str(web), "show", match.group(1) + ":docs/sync/automation/v1/golden_definitions.json"],
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, "Pinned Web predates the Automation feed.")
        self.assertEqual(result.stdout, (desktop / "protocol/automation/v1/golden_definitions.json").read_bytes())
        manifest = subprocess.run(["git", "-C", str(web), "show", match.group(1) + ":docs/api/openapi.json"],
                                  capture_output=True, timeout=10)
        self.assertEqual(manifest.returncode, 0)
        operation = json.loads(manifest.stdout)["paths"]["/api/v1/sites/{site_key}/sync/automations"]["get"]
        self.assertEqual(operation["security"], [{"edgeBearer": []}])
        self.assertEqual(operation["x-required-scopes"], ["sync:read"])

    def test_default_web_ci_pin_accepts_timed_omission_payload_without_fictitious_winner(self):
        desktop = Path(__file__).resolve().parents[1]
        web = desktop.parent / 'Web'
        if not (web / 'docs/api/openapi.json').is_file():
            self.skipTest('Pinned timed omission check requires the sibling Web checkout.')
        workflow = (desktop / '.github/workflows/ecosystem-integration.yml').read_text(encoding='utf-8')
        match = re.search(r"inputs\.web_ref\s*\|\|\s*'([0-9a-f]{40})'", workflow)
        self.assertIsNotNone(match)
        for name in ('contract.schema.json', 'golden_omissions.json'):
            result = subprocess.run(['git', '-C', str(web), 'show', match.group(1) + ':docs/sync/automation-omission/v2/' + name],
                                    capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, 'Pinned Web predates timed omission payload2.')
            self.assertEqual(result.stdout, (desktop / 'protocol/automation-omission/v2' / name).read_bytes())
        for path, marker in (
            ('app/Support/SyncV2/SyncBatch.php', 'TimedAutomationOmission::validate'),
            ('app/Repositories/Core/SyncIngestRepository.php', 'projectTimedAutomationOmission'),
        ):
            source = subprocess.run(['git', '-C', str(web), 'show', match.group(1) + ':' + path],
                                    capture_output=True, text=True, encoding='utf-8', timeout=10)
            self.assertEqual(source.returncode, 0)
            self.assertIn(marker, source.stdout, 'Pinned provider must import history, not only contain a pure contract.')

    def _workspace(self, root: Path) -> tuple[Path, Path, Path]:
        roots = {
            "desktop": root / "Desktop",
            "web": root / "Web",
            "mobile": root / "Mobile",
        }
        documents = {
            "Calendar policy omission schema": {"type": "object"},
            "Calendar policy omission fixtures": {"valid": []},
            "Automation feed definitions": {"schema": "hydrobox.automation-feed.v1", "definitions": []},
            "Sync v1 golden batches": {"valid": [{"name": "sync"}]},
            "MQTT v1 golden messages": {"contract_version": 1, "valid": []},
            "Local command registration schema": {"$defs": {"registration": {"type": "object"}}},
            "Local command registration fixtures": {"schema": "hydrobox.local-command-registration-fixtures.v1", "valid": []},
            "Control authority schema": {"$defs": {"change": {"type": "object"}}},
            "Control authority fixtures": {"schema": "hydrobox.control-authority-fixtures.v1", "valid": []},
            "Calendar command registration schema": {"$defs": {"registration": {"type": "object"}}},
            "Calendar command registration fixtures": {"schema": "hydrobox.local-command-registration-fixtures.v2", "valid": []},
            "Automation omission schema": {"$defs": {"omission": {"type": "object"}}},
            "Automation omission fixtures": {"schema": "hydrobox.automation-omission-fixtures.v1", "valid": []},
            "Timed automation omission schema": {"type": "object"},
            "Timed automation omission fixtures": {"valid": []},
            "Sync v2 schema": {"type": "object"},
            "Sync v2 fixtures": {"schema": "hydrobox.sync-batch-fixtures.v2", "valid": []},
            "Timed calendar registration schema": {"type": "object"},
            "Timed calendar registration fixtures": {"schema": "hydrobox.timed-calendar-registration-fixtures.v3", "valid": []},
            "Mobile API v1 operations": {
                "schema": "hydrobox.mobile-api-consumer.v1",
                "api_version": "1",
                "base_path": "/api/v1",
                "operations": [{"id": "auth.issue_token"}],
            },
        }
        for mirror in MIRRORS:
            payload = (json.dumps(documents[mirror.name], indent=2) + "\n").encode()
            for repo, relative in (
                (mirror.left_repo, mirror.left_path),
                (mirror.right_repo, mirror.right_path),
            ):
                target = roots[repo] / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(payload)
        return roots["desktop"], roots["web"], roots["mobile"]

    def test_accepts_byte_identical_valid_contracts(self):
        with TemporaryDirectory() as directory:
            roots = self._workspace(Path(directory))
            evidence = verify_contracts(*roots)

            self.assertEqual(21, len(evidence))
        self.assertIn("operations=1", evidence[-1])

    def test_rejects_format_only_drift(self):
        with TemporaryDirectory() as directory:
            desktop, web, mobile = self._workspace(Path(directory))
            target = web / "docs/mqtt/v1/golden_messages.json"
            target.write_text(json.dumps(json.loads(target.read_text())), encoding="utf-8")

            with self.assertRaisesRegex(ContractVerificationError, "not byte-identical"):
                verify_contracts(desktop, web, mobile)

    def test_rejects_semantic_drift(self):
        with TemporaryDirectory() as directory:
            desktop, web, mobile = self._workspace(Path(directory))
            target = mobile / "docs/api/v1/mobile_v1_operations.json"
            document = json.loads(target.read_text())
            document["operations"][0]["id"] = "different.operation"
            target.write_text(json.dumps(document), encoding="utf-8")

            with self.assertRaisesRegex(ContractVerificationError, "differs semantically"):
                verify_contracts(desktop, web, mobile)

    def test_default_web_ci_pin_matches_control_authority_contract(self):
        desktop = Path(__file__).resolve().parents[1]
        web = desktop.parent / "Web"
        if not (web / "docs/api/openapi.json").is_file():
            self.skipTest("Pinned authority contract check requires the sibling Web checkout.")
        workflow = (desktop / ".github/workflows/ecosystem-integration.yml").read_text(encoding="utf-8")
        match = re.search(r"inputs\.web_ref\s*\|\|\s*'([0-9a-f]{40})'", workflow)
        self.assertIsNotNone(match)
        for name in ("contract.schema.json", "golden_authority.json"):
            result = subprocess.run(
                ["git", "-C", str(web), "show", match.group(1) + ":docs/sync/control-authority/v1/" + name],
                capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, "Pinned Web predates the control authority contract.")
            self.assertEqual(result.stdout, (desktop / "protocol/control-authority/v1" / name).read_bytes())
        result = subprocess.run(
            ["git", "-C", str(web), "show", match.group(1) + ":docs/api/openapi.json"],
            capture_output=True, text=True, encoding="utf-8", timeout=10,
        )
        self.assertEqual(result.returncode, 0)
        manifest = json.loads(result.stdout)
        operation = manifest["paths"]["/api/v1/sites/{site_key}/sync/control-authority"]["post"]
        self.assertEqual(operation["security"], [{"edgeBearer": []}])
        self.assertEqual(operation["x-required-scopes"], ["sync:write"])
        self.assertEqual(operation["x-hydrobox-implementation"], "IMPLEMENTED")
        self.assertIn(
            {"$ref": "../sync/control-authority/v1/contract.schema.json#/$defs/commandEnvelope"},
            manifest["components"]["schemas"]["CatchUpIntent"]["oneOf"],
        )
        for relative_path in (
            "app/Repositories/Core/ControlRepository.php",
            "tests/Feature/Api/V1/ControlAuthorityCommandTest.php",
            "scripts/sync-v1-test-bridge.php",
        ):
            result = subprocess.run(
                ["git", "-C", str(web), "show", match.group(1) + ":" + relative_path],
                capture_output=True, text=True, encoding="utf-8", timeout=10,
            )
            self.assertEqual(result.returncode, 0, "Pinned Web predates atomic authority command creation.")
            self.assertIn("createAuthorityCommand", result.stdout)
        profile = (desktop / "scripts/verify-ecosystem-integration.ps1").read_text(encoding="utf-8")
        self.assertIn("tests/Feature/Api/V1/ControlAuthorityCommandTest.php", profile)


if __name__ == "__main__":
    unittest.main()
