"""Original recovery session proof; no listener, password delegation or hardware."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.simulation import FakeClock
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.local_recovery import LocalRecoveryAccess
from hydrobox_edge.application.local_camera_authority import LocalCameraAuthority
from hydrobox_edge.domain.errors import StoreError
from hydrobox_edge.domain.local_recovery import ABSOLUTE_MS, IDLE_MS, RecoveryBusy, RecoveryDenied, RecoveryUnavailable
from tests.integration.test_local_recovery_access import SyntheticHasher
from tests.unit.test_local_recovery import PASSWORD, credential


SCOPE = {'site_key': 'university-lab', 'device_key': 'edge_main'}


class CameraAuthorityFixture:
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = SQLiteEventStore(Path(self.directory.name) / 'fixture.sqlite3')
        self.store.open()
        self.addCleanup(self.store.close)
        self.clock = FakeClock()
        self.hasher = SyntheticHasher()
        self.access = LocalRecoveryAccess(store=self.store, clock=self.clock, hasher=self.hasher)
        self.addAsyncCleanup(self.access.aclose)
        self.access.install_credential_for_owner(credential())
        self.channel = object()
        self.grant = await self.access.login(PASSWORD, channel=self.channel)
        self.reference = self.access.camera_reference_for_owner(self.grant.token, channel=self.channel)

    def budget(self):
        return self.access.authorize_camera_reference_for_owner(self.reference)


class CameraReadReferenceTests(CameraAuthorityFixture, unittest.IsolatedAsyncioTestCase):
    async def test_owner_reference_hides_original_token_hash_and_only_returns_read_budget(self):
        before = '\n'.join(self.store._connection.iterdump())
        budget = self.budget()
        self.assertEqual(budget.principal, self.grant.principal)
        self.assertEqual(budget.principal.scopes, ('sensors.read', 'actuators.state.read'))
        self.assertEqual(budget.remaining_ms, ABSOLUTE_MS)
        self.assertEqual(budget.expires_at_ms, ABSOLUTE_MS)
        self.assertNotIn(self.grant.token, repr(self.reference))
        self.assertNotIn(self.access._token_key(self.grant.token), repr(self.reference))
        self.assertFalse(hasattr(budget, 'token'))
        self.assertEqual('\n'.join(self.store._connection.iterdump()), before)
        self.assertEqual(self.hasher.calls, 1)

    async def test_reference_from_another_access_owner_or_wire_shape_is_denied(self):
        other = LocalRecoveryAccess(store=self.store, clock=self.clock, hasher=self.hasher)
        self.addAsyncCleanup(other.aclose)
        for reference in (None, object(), self.grant.token,
                          {'owner': self.access, 'token': self.grant.token}, self.reference):
            with self.subTest(kind=type(reference).__name__), self.assertRaises(RecoveryDenied):
                other.authorize_camera_reference_for_owner(reference)

    async def test_token_cannot_be_attached_to_another_channel_and_reference_is_not_control_token(self):
        with self.assertRaises(RecoveryDenied):
            self.access.camera_reference_for_owner(self.grant.token, channel=object())
        with self.assertRaises(RecoveryDenied):
            self.access.authorize_command_for_owner(self.reference, channel=self.channel)

    async def test_logout_and_credential_rotation_revoke_original_reference(self):
        self.access.close_channel(self.channel)
        with self.assertRaises(RecoveryDenied):
            self.budget()
        grant = await self.access.login(PASSWORD, channel=self.channel)
        reference = self.access.camera_reference_for_owner(grant.token, channel=self.channel)
        self.access.install_credential_for_owner(credential())
        with self.assertRaises(RecoveryDenied):
            self.access.authorize_camera_reference_for_owner(reference)

    async def test_exact_idle_boundary_denies_camera_without_rejuvenating_session(self):
        self.clock.advance_ms(IDLE_MS)
        with self.assertRaises(RecoveryDenied):
            self.budget()
        self.assertEqual(self.access._sessions, {})

    async def near_absolute_boundary(self):
        for _ in range(23):
            self.clock.advance_ms(20 * 60 * 1000)
            self.budget()
        self.clock.advance_ms(20 * 60 * 1000 - 1)

    async def test_active_camera_reads_never_extend_absolute_eight_hour_limit(self):
        await self.near_absolute_boundary()
        self.assertEqual(self.budget().remaining_ms, 1)
        self.assertEqual(self.budget().expires_at_ms, ABSOLUTE_MS)
        self.clock.advance_ms(1)
        with self.assertRaises(RecoveryDenied):
            self.budget()

    async def test_credential_query_crossing_absolute_deadline_does_not_authorize_a_lease(self):
        await self.near_absolute_boundary()
        state = self.access._state
        def slow_state():
            self.clock.advance_ms(2)
            return state()
        with patch.object(self.access, '_state', side_effect=slow_state), self.assertRaises(RecoveryDenied):
            self.budget()
        self.assertEqual(self.access._sessions, {})

    async def test_unavailable_store_does_not_turn_reference_into_cached_permission(self):
        with patch.object(self.store, 'recovery_state', side_effect=StoreError('synthetic failure')):
            with self.assertRaises(RecoveryUnavailable):
                self.budget()
        self.assertEqual(self.budget().remaining_ms, ABSOLUTE_MS)

    async def test_closing_one_channel_keeps_other_viewer_authorized(self):
        other_channel = object()
        grant = await self.access.login(PASSWORD, channel=other_channel)
        other_ref = self.access.camera_reference_for_owner(grant.token, channel=other_channel)
        self.access.close_channel(self.channel)
        with self.assertRaises(RecoveryDenied):
            self.budget()
        self.assertEqual(self.access.authorize_camera_reference_for_owner(other_ref).principal, grant.principal)

    async def test_recovery_shutdown_and_monotonic_regression_do_not_restore_reference(self):
        self.clock.advance_ms(100)
        self.budget()
        self.clock._monotonic_ms = 50
        with self.assertRaises(RecoveryDenied):
            self.budget()
        await self.access.aclose()
        with self.assertRaises(RecoveryDenied):
            self.budget()


class LocalCameraAuthorityTests(CameraAuthorityFixture, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.authority = LocalCameraAuthority(access=self.access, clock=self.clock, **SCOPE)
        self.addCleanup(self.authority.close)
        self.service = object()

    def ticket(self, **options):
        return self.authority.issue(options.pop('token', self.grant.token),
            channel=options.pop('channel', self.channel), viewer_uid=options.pop('viewer_uid', 1000), **options)

    def consume(self, ticket, **options):
        return self.authority.consume(ticket.token, viewer_uid=options.pop('viewer_uid', 1000),
            service_channel=options.pop('service_channel', self.service),
            **{**SCOPE, **options})

    def renew(self, lease, **options):
        return self.authority.renew(lease.token, service_channel=options.pop('service_channel', self.service), **options)

    async def test_ticket_lease_are_scoped_separate_one_use_hash_only_and_never_persisted(self):
        before = '\n'.join(self.store._connection.iterdump())
        ticket = self.ticket()
        lease = self.consume(ticket)
        self.assertEqual((ticket.kind, ticket.valid_for_ms), ('ticket', 5000))
        self.assertEqual((lease.kind, lease.valid_for_ms), ('lease', 1000))
        self.assertNotEqual(ticket.token, lease.token)
        self.assertEqual((lease.site_key, lease.device_key), tuple(SCOPE.values()))
        for secret in (self.grant.token, ticket.token, lease.token):
            self.assertNotIn(secret, repr(self.authority._slots))
            self.assertNotIn(secret, repr(ticket) + repr(lease))
        self.assertEqual('\n'.join(self.store._connection.iterdump()), before)
        self.assertEqual(self.hasher.calls, 1)
        with self.assertRaises(RecoveryDenied):
            self.consume(ticket)
        with self.assertRaises(RecoveryDenied):
            self.access.authorize_command_for_owner(lease.token, channel=self.channel)

    async def test_wrong_uid_scope_service_or_token_kind_cannot_consume_permission(self):
        ticket = self.ticket()
        for changes in ({'viewer_uid': 1001}, {'viewer_uid': True}, {'site_key': 'other-site'},
                        {'device_key': 'other-device'}, {'service_channel': None}):
            with self.subTest(changes=changes), self.assertRaises(RecoveryDenied):
                self.consume(ticket, **changes)
        with self.assertRaises(RecoveryDenied):
            self.authority.renew(ticket.token, service_channel=self.service)
        lease = self.consume(ticket)
        with self.assertRaises(RecoveryDenied):
            self.authority.consume(lease.token, viewer_uid=1000, service_channel=self.service, **SCOPE)
        with self.assertRaises(RecoveryDenied):
            self.authority.consume(self.grant.token, viewer_uid=1000, service_channel=self.service, **SCOPE)

    async def test_exact_ticket_deadline_and_exact_lease_deadline_deny_without_replay(self):
        ticket = self.ticket()
        self.clock.advance_ms(5000)
        with self.assertRaises(RecoveryDenied):
            self.consume(ticket)
        lease = self.consume(self.ticket())
        self.clock.advance_ms(500)
        self.assertEqual(self.renew(lease).valid_for_ms, 1000)
        self.clock.advance_ms(1000)
        with self.assertRaises(RecoveryDenied):
            self.renew(lease)
        replacement = self.consume(self.ticket())
        self.assertNotEqual(replacement.token, lease.token)

    async def test_other_service_connection_cannot_renew_or_release_and_disconnect_revokes_only_its_leases(self):
        lease = self.consume(self.ticket())
        other = object()
        with self.assertRaises(RecoveryDenied):
            self.renew(lease, service_channel=other)
        with self.assertRaises(RecoveryDenied):
            self.authority.release(lease.token, service_channel=other)
        self.authority.close_service_channel(other)
        self.assertEqual(self.renew(lease).valid_for_ms, 1000)
        self.authority.close_service_channel(self.service)
        with self.assertRaises(RecoveryDenied):
            self.renew(lease)
        self.assertEqual(self.access.authorize_read(self.grant.token, channel=self.channel), self.grant.principal)

    async def test_logout_rotation_and_authority_close_never_leave_a_renewable_lease(self):
        lease = self.consume(self.ticket())
        self.access.close_channel(self.channel)
        with self.assertRaises(RecoveryDenied):
            self.renew(lease)
        self.grant = await self.access.login(PASSWORD, channel=self.channel)
        lease = self.consume(self.ticket())
        self.access.install_credential_for_owner(credential())
        with self.assertRaises(RecoveryDenied):
            self.renew(lease)
        self.authority.close()
        with self.assertRaises(RecoveryDenied):
            self.ticket()

    async def test_last_absolute_milliseconds_cap_the_lease_and_are_never_renewed(self):
        for _ in range(23):
            self.clock.advance_ms(20 * 60 * 1000)
            self.budget()
        self.clock.advance_ms(20 * 60 * 1000 - 250)
        lease = self.consume(self.ticket())
        self.assertEqual(lease.valid_for_ms, 250)
        self.clock.advance_ms(249)
        self.assertEqual(self.renew(lease).valid_for_ms, 1)
        self.clock.advance_ms(1)
        with self.assertRaises(RecoveryDenied):
            self.renew(lease)

    async def assert_slow_validation_does_not_revive(self, kind):
        permit = self.ticket()
        if kind == 'lease':
            permit = self.consume(permit)
        self.clock.advance_ms(4999 if kind == 'ticket' else 999)
        validate = self.access.authorize_camera_reference_for_owner
        def slow(reference):
            result = validate(reference)
            self.clock.advance_ms(2)
            return result
        with patch.object(self.access, 'authorize_camera_reference_for_owner', side_effect=slow):
            with self.assertRaises(RecoveryDenied):
                self.consume(permit) if kind == 'ticket' else self.renew(permit)
        self.assertEqual(self.authority._slots, {})

    async def test_validation_crossing_ticket_expiry_does_not_issue_late_lease(self):
        await self.assert_slow_validation_does_not_revive('ticket')

    async def test_validation_crossing_lease_expiry_does_not_rejuvenate_permission(self):
        await self.assert_slow_validation_does_not_revive('lease')

    async def test_reference_failure_keeps_no_cached_permission_but_store_recovery_needs_no_new_password(self):
        lease = self.consume(self.ticket())
        with patch.object(self.store, 'recovery_state', side_effect=StoreError('synthetic unavailable')):
            with self.assertRaises(RecoveryUnavailable):
                self.renew(lease)
        self.assertEqual(self.renew(lease).valid_for_ms, 1000)
        self.assertEqual(self.hasher.calls, 1)

    async def test_replacement_and_release_keep_original_login_and_other_channels(self):
        first = self.ticket()
        replacement = self.ticket()
        with self.assertRaises(RecoveryDenied):
            self.consume(first)
        lease = self.consume(replacement)
        other_channel = object()
        other_grant = await self.access.login(PASSWORD, channel=other_channel)
        other_ticket = self.ticket(token=other_grant.token, channel=other_channel)
        other_lease = self.consume(other_ticket)
        self.authority.close_owner_channel(self.channel)
        with self.assertRaises(RecoveryDenied):
            self.renew(lease)
        self.assertEqual(self.renew(other_lease).valid_for_ms, 1000)
        self.authority.release(other_lease.token, service_channel=self.service)
        self.authority.release(other_lease.token, service_channel=self.service)
        self.assertEqual(self.access.authorize_read(other_grant.token, channel=other_channel), other_grant.principal)

    async def test_four_slot_bound_and_replacing_same_channel_do_not_allocate_a_queue(self):
        self.ticket()
        for _ in range(3):
            channel = object()
            grant = await self.access.login(PASSWORD, channel=channel)
            self.ticket(token=grant.token, channel=channel)
        self.assertEqual(len(self.authority._slots), 4)
        self.ticket()
        self.assertEqual(len(self.authority._slots), 4)
        self.access.close_channel(self.channel)
        channel = object()
        grant = await self.access.login(PASSWORD, channel=channel)
        with self.assertRaises(RecoveryBusy):
            self.ticket(token=grant.token, channel=channel)
        self.clock.advance_ms(5000)
        self.ticket(token=grant.token, channel=channel)
        self.assertEqual(len(self.authority._slots), 1)

    async def test_bad_nonce_provider_and_collision_do_not_replace_an_existing_ticket(self):
        self.authority._factory = lambda: 'a' * 64
        ticket = self.ticket()
        with self.assertRaises(RecoveryUnavailable):
            self.ticket()
        self.authority._factory = lambda: 'invalid'
        with self.assertRaises(RecoveryUnavailable):
            self.ticket()
        self.authority._factory = lambda: 'b' * 64
        self.assertEqual(self.consume(ticket).kind, 'lease')

    async def test_epoch_change_or_regression_denies_old_capabilities_while_utc_jump_does_not(self):
        from datetime import timedelta
        lease = self.consume(self.ticket())
        self.clock._now += timedelta(days=300)
        self.clock.advance_ms(500)
        self.assertEqual(self.renew(lease).valid_for_ms, 1000)
        self.clock._epoch = 'new-boot'
        with self.assertRaises(RecoveryDenied):
            self.renew(lease)
        self.assertEqual(self.authority._slots, {})

    async def test_none_cleanup_channels_do_not_revoke_other_pending_tickets(self):
        ticket = self.ticket()
        self.authority.close_service_channel(None)
        self.authority.close_owner_channel(None)
        self.assertEqual(self.consume(ticket).kind, 'lease')
