from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import struct
import unittest
from unittest.mock import Mock, patch

from hydrobox_edge.config import EdgeConfig
from hydrobox_edge.domain.errors import ConfigurationError
from hydrobox_edge.domain.local_admin_protocol import InvalidAdminDocument, decode_request, encode_document
from hydrobox_edge.domain.local_recovery import RecoveryProvisionReceipt
from hydrobox_edge.adapters.local_admin_client import LocalAdminClient, LocalAdminError
from hydrobox_edge.recovery_main import main
from tests.unit.test_local_recovery import PASSWORD, PRINCIPAL

GEN = "22222222-2222-4222-8222-222222222222"
RECEIPT = RecoveryProvisionReceipt(PRINCIPAL, GEN, "33333333-3333-4333-8333-333333333333")


class AdminProtocolTests(unittest.TestCase):
    def test_only_status_and_bounded_explicit_provision_are_accepted(self):
        for request in ({"v": 1, "id": "x", "op": "status"},
                        {"v": 1, "id": "x", "op": "provision", "password": PASSWORD, "expected_generation": None}):
            self.assertEqual(decode_request(encode_document(request)), request)

    def test_unknown_fields_versions_generation_and_secrets_are_rejected_without_echo(self):
        base = {"v": 1, "id": "x", "op": "provision", "password": PASSWORD, "expected_generation": None}
        for changes in ({"v": True}, {"v": 2}, {"uid": 0}, {"role": "admin"},
                        {"expected_generation": "bad"}, {"password": "short"}, {"password": 5}, {"op": "reset"}):
            with self.assertRaises(InvalidAdminDocument) as caught:
                decode_request(encode_document({**base, **changes}))
            self.assertNotIn(PASSWORD, str(caught.exception))

    def test_duplicate_nonfinite_oversize_and_bad_unicode_fail_closed(self):
        for wire in (b'{"v":1,"v":1,"id":"x","op":"status"}\n', b'[]\n', b'\xff\n',
                     b'{"v":1,"id":"x","op":"status","x":NaN}\n', b' ' * 4097 + b'\n'):
            with self.assertRaises(InvalidAdminDocument):
                decode_request(wire)

    def test_admin_path_is_independent_opt_in_and_outside_private_and_reader_trees(self):
        root = Path(Path.cwd().anchor)
        base = {"HYDROBOX_EDGE_SITE_ID": "site_test", "HYDROBOX_EDGE_DEVICE_ID": "edge_test",
                "HYDROBOX_EDGE_STATE_DIR": str(root / "private")}
        self.assertIsNone(EdgeConfig.from_environment(base).local_admin)
        cfg = EdgeConfig.from_environment({**base, "HYDROBOX_EDGE_LOCAL_ADMIN_SOCKET": str(root / "admin" / "a.sock")})
        self.assertIsNone(cfg.local_read)
        for path in ("relative", str(root / "private" / "a.sock"), str(root / "reader" / "a.sock"),
                     str(root / "reader" / "nested" / "a.sock")):
            with self.assertRaises(ConfigurationError):
                EdgeConfig.from_environment({**base, "HYDROBOX_EDGE_LOCAL_ADMIN_SOCKET": path,
                    "HYDROBOX_EDGE_LOCAL_READ_SOCKET": str(root / "reader" / "r.sock"),
                    "HYDROBOX_EDGE_LOCAL_READ_ALLOWED_UIDS": "1000"})


class AdminCLITests(unittest.TestCase):
    def invoke(self, operation="init", *, generation=None, answers=(PASSWORD, PASSWORD), tty=True, uid=0, fail=None):
        client = Mock()
        client.status.return_value = generation
        client.provision.return_value = RECEIPT
        if fail:
            client.status.side_effect = fail
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err), \
                patch("hydrobox_edge.recovery_main.sys.platform", "linux"), \
                patch("hydrobox_edge.recovery_main.os.geteuid", return_value=uid, create=True), \
                patch("hydrobox_edge.recovery_main.LocalAdminClient", return_value=client) as factory, \
                patch.object(sys.stdin, "isatty", return_value=tty), patch.object(err, "isatty", return_value=tty), \
                patch("hydrobox_edge.recovery_main.getpass.getpass", side_effect=answers) as prompt:
            result = main([operation, "--socket", "/explicit/admin.sock", "--server-uid", "1001"])
        self.assertNotIn(PASSWORD, out.getvalue() + err.getvalue())
        return result, client, factory, prompt, out.getvalue(), err.getvalue()

    def test_init_and_rotate_use_hidden_confirmation_and_exact_generation(self):
        for operation, generation in (("init", None), ("rotate", GEN)):
            result, client, _, prompt, out, _ = self.invoke(operation, generation=generation)
            self.assertEqual(result, 0)
            self.assertEqual(prompt.call_count, 2)
            client.provision.assert_called_once_with(PASSWORD, expected_generation=generation)
            client.close.assert_called_once()
            self.assertEqual(json.loads(out)["status"], "confirmed")

    def test_status_has_no_prompt_or_mutation(self):
        result, client, _, prompt, out, _ = self.invoke("status", generation=GEN, tty=False)
        self.assertEqual(result, 0)
        prompt.assert_not_called()
        client.provision.assert_not_called()
        self.assertEqual(json.loads(out), {"provisioned": True, "generation": GEN})

    def test_nonroot_cannot_even_construct_client_or_prompt(self):
        result, _, factory, prompt, _, _ = self.invoke(uid=1000)
        self.assertEqual(result, 2)
        factory.assert_not_called()
        prompt.assert_not_called()

    def test_untrusted_service_or_non_tty_never_requests_password(self):
        for kwargs in ({"fail": LocalAdminError("untrusted")}, {"tty": False}):
            result, client, _, prompt, _, _ = self.invoke(**kwargs)
            self.assertEqual(result, 2)
            prompt.assert_not_called()
            client.provision.assert_not_called()
            client.close.assert_called_once()

    def test_init_existing_and_rotate_absent_reject_before_prompt(self):
        for operation, gen in (("init", GEN), ("rotate", None)):
            result, client, _, prompt, _, _ = self.invoke(operation, generation=gen)
            self.assertEqual(result, 2)
            prompt.assert_not_called()
            client.provision.assert_not_called()

    def test_mismatch_and_getpass_echo_warning_never_send_password(self):
        import getpass
        for answers in ((PASSWORD, PASSWORD + "different"), (getpass.GetPassWarning("private-warning"),)):
            result, client, _, _, _, err = self.invoke(answers=answers)
            self.assertEqual(result, 2)
            client.provision.assert_not_called()
            self.assertNotIn("private-warning", err)

    def test_parser_does_not_echo_unsupported_secret_arguments(self):
        out = StringIO()
        with redirect_stderr(out), self.assertRaises(SystemExit):
            main(["init", "--socket", "/explicit/a.sock", "--server-uid", "1", "--password", PASSWORD])
        self.assertNotIn(PASSWORD, out.getvalue())


class AdminClientTests(unittest.TestCase):
    def test_kernel_server_identity_is_checked_before_any_exchange(self):
        connection = Mock()
        connection.getsockopt.return_value = struct.pack("3i", 123, 2000, 2000)
        with patch("hydrobox_edge.adapters.local_admin_client.sys.platform", "linux"), \
                patch("hydrobox_edge.adapters.local_admin_client.os.geteuid", return_value=0, create=True), \
                patch("hydrobox_edge.adapters.local_admin_client.socket.SO_PEERCRED", 17, create=True), \
                patch("hydrobox_edge.adapters.local_admin_client.socket.AF_UNIX", 1, create=True), \
                patch("hydrobox_edge.adapters.local_admin_client.socket.socket", return_value=connection), \
                patch.object(LocalAdminClient, "_endpoint", return_value=(1, 1)), self.assertRaises(LocalAdminError):
            LocalAdminClient(Path(Path.cwd().anchor) / "admin" / "a.sock", 1001)
        connection.sendall.assert_not_called()
        connection.close.assert_called_once()

    def client_with_response(self, response):
        client = LocalAdminClient.__new__(LocalAdminClient)
        client._socket = Mock()
        client._socket.recv.return_value = response
        return client

    def test_bad_response_schema_correlation_or_error_never_exposes_wire(self):
        documents = (
            {"v": 1, "id": "wrong", "ok": True, "data": {"generation": GEN}},
            {"v": 1, "id": "test", "ok": True, "data": {"generation": True}},
            {"v": 1, "id": "test", "ok": True, "data": {"generation": GEN, "password": PASSWORD}},
            {"v": 1, "id": "test", "ok": False, "error": {"code": PASSWORD}},
        )
        with patch("hydrobox_edge.adapters.local_admin_client.secrets.token_hex", return_value="test"):
            for document in documents:
                client = self.client_with_response(encode_document(document))
                with self.assertRaises(LocalAdminError) as caught:
                    client.status()
                self.assertNotIn(PASSWORD, str(caught.exception))
                self.assertIsNone(client._socket)

    def test_busy_and_uncertain_transport_never_retry(self):
        with patch("hydrobox_edge.adapters.local_admin_client.secrets.token_hex", return_value="test"):
            client = self.client_with_response(encode_document({"v": 1, "id": "test", "ok": False,
                                                               "error": {"code": "busy"}}))
            connection = client._socket
            with self.assertRaises(LocalAdminError) as caught:
                client.status()
            self.assertEqual(caught.exception.code, "busy")
            connection.sendall.assert_called_once()
            client = self.client_with_response(b"")
            connection = client._socket
            with self.assertRaises(LocalAdminError):
                client.provision(PASSWORD, expected_generation=None)
            connection.sendall.assert_called_once()
