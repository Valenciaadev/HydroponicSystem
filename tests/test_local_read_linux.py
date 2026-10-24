"""Opt-in by platform/dependencies: Qt→client→real Linux IPC→same Edge store.

The native Desktop package intentionally has no Edge import/runtime. Ecosystem
tests install both; standalone runs need Edge's source on PYTHONPATH. No device,
network, real password or persistent database is accessed.
"""
import asyncio
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import unittest

from PyQt5.QtCore import QCoreApplication, QEvent
from PyQt5.QtWidgets import QApplication

from config.local_read import LocalReadConfig
from controllers.local_read_controller import LocalReadController
from tests.test_local_read_client import PASSWORD, PRINCIPAL
from views.local_read_dialog import LocalReadDialog


@unittest.skipUnless(sys.platform == "linux" and importlib.util.find_spec("hydrobox_edge") is not None,
                     "real IPC requires Linux and the separate Edge test dependency")
class LocalReadLinuxTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    async def test_real_ui_read_and_close_preserve_another_connection_and_no_commands(self):
        from hydrobox_edge.adapters.simulation import FakeClock
        from hydrobox_edge.adapters.sqlite import SQLiteEventStore
        from hydrobox_edge.adapters.unix_local_read import UnixLocalReadServer
        from hydrobox_edge.application.local_recovery import LocalRecoveryAccess
        from hydrobox_edge.domain.local_recovery import RecoveryCredential
        from hydrobox_edge.domain.local_snapshot import project_local_snapshot
        from services.local_read_client import LocalReadClient

        async def until(predicate):
            async def wait():
                while not predicate():
                    self.app.processEvents()
                    await asyncio.sleep(0.005)
            await asyncio.wait_for(wait(), 4)

        class Hasher:
            def verify(self, password, _record):
                return password == PASSWORD

        clock = FakeClock()
        class Source:
            def snapshot(self):
                return project_local_snapshot(now=clock.now_utc(), boot_id=None, edge_session=None,
                    link_online=False, telemetry={}, reported_states={}, telemetry_freshness={}, freshness_ms=5000)

        with tempfile.TemporaryDirectory(prefix="hb-qt-") as directory:
            root = Path(directory)
            ipc = root / "ipc"
            ipc.mkdir(mode=0o750)
            store = SQLiteEventStore(root / "private" / "edge.sqlite3", private=True)
            store.open()
            access = LocalRecoveryAccess(store=store, clock=clock, hasher=Hasher())
            access.install_credential_for_owner(RecoveryCredential(PRINCIPAL,
                "22222222-2222-4222-8222-222222222222", b"0" * 16, b"1" * 32))
            server = UnixLocalReadServer(path=ipc / "read.sock", allowed_uids=frozenset({os.geteuid()}),
                                        access=access, source=Source())
            controller = LocalReadController(LocalReadConfig(str(ipc / "read.sock"), os.geteuid()))
            dialog = LocalReadDialog(controller)
            other = LocalReadClient(ipc / "read.sock", os.geteuid())
            try:
                await server.start()
                await asyncio.to_thread(other.login, PASSWORD)
                dialog.show()
                dialog.password.setText(PASSWORD)
                dialog.submit.click()
                await until(lambda: controller.snapshot is not None and not controller.busy)
                self.assertEqual(dialog.readings.item(0, 1).text(), "Sin lectura")
                self.assertEqual(len(access._sessions), 2)
                dialog.reject()
                await until(lambda: not controller.busy and len(access._sessions) == 1)
                self.assertEqual(len((await asyncio.to_thread(other.snapshot)).sensors), 6)
                self.assertEqual(list(store.pending_commands(10)), [])
                self.assertEqual(list(store.pending_outbox(10)), [])
            finally:
                dialog.reject()
                controller.close()
                await until(lambda: not controller.busy)
                other.close()
                await server.close()
                await access.aclose()
                store.close()
                dialog.deleteLater()
                controller.deleteLater()
                QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
                self.app.processEvents()
