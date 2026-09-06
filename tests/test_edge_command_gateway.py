import unittest

from services.edge_command_gateway import (
    DisabledEdgeCommandGateway,
    SimulatedEdgeCommandGateway,
)


COMMAND = {
    "command_uuid": "22222222-2222-4222-8222-222222222222",
    "actuator_key": "fan",
    "command_key": "set_state",
    "target_state": 1,
    "duration_ms": None,
}


class EdgeCommandGatewayTests(unittest.TestCase):
    def test_simulated_gateway_preserves_uuid_without_faking_ack(self):
        gateway = SimulatedEdgeCommandGateway()
        self.assertFalse(gateway.is_available())
        gateway.start()

        self.assertTrue(gateway.submit_command(COMMAND))
        self.assertEqual(gateway.submitted_commands[0]["command_uuid"], COMMAND["command_uuid"])
        self.assertNotIn("status_key", gateway.submitted_commands[0])
        gateway.close()
        self.assertFalse(gateway.is_available())

    def test_disabled_and_rejecting_gateways_fail_closed(self):
        self.assertFalse(DisabledEdgeCommandGateway().submit_command(COMMAND))
        rejecting = SimulatedEdgeCommandGateway(accepting=False)
        rejecting.start()
        self.assertFalse(rejecting.submit_command(COMMAND))
        self.assertEqual(rejecting.submitted_commands, [])

    def test_invalid_or_noncanonical_command_is_rejected(self):
        gateway = SimulatedEdgeCommandGateway()
        gateway.start()
        invalid = dict(COMMAND, command_uuid="not-a-uuid")
        with self.assertRaises(ValueError):
            gateway.submit_command(invalid)

    def test_simulated_gateway_publishes_isolated_event_copies(self):
        gateway = SimulatedEdgeCommandGateway()
        telemetry = []
        measurements = []
        unsubscribe = gateway.subscribe_telemetry(telemetry.append)
        gateway.subscribe_measurement_saved(measurements.append)
        gateway.start()

        payload = {"air_temperature": 24.5}
        gateway.publish_telemetry(payload)
        payload["air_temperature"] = 99
        gateway.publish_measurement_saved({"batch_uuid": "batch-1"})

        self.assertEqual(telemetry, [{"air_temperature": 24.5}])
        self.assertEqual(measurements, [{"batch_uuid": "batch-1"}])
        unsubscribe()
        gateway.publish_telemetry({"air_temperature": 22})
        self.assertEqual(len(telemetry), 1)
        invalid = dict(COMMAND, command_key="run_for", target_state=None, duration_ms=True)
        with self.assertRaises(ValueError):
            gateway.submit_command(invalid)
        invalid = dict(COMMAND, target_state=False)
        with self.assertRaises(ValueError):
            gateway.submit_command(invalid)


if __name__ == "__main__":
    unittest.main()
