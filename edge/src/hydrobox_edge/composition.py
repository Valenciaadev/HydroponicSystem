"""Fail-closed composition root for the current simulated Edge runtime."""

from __future__ import annotations

from dataclasses import dataclass
import random
from uuid import uuid4

from .adapters.serial.physical_link import PhysicalLink
from .adapters.serial.protocol_v1 import ProtocolV1Codec
from .adapters.systemd_retention_time import SystemdRetentionTimeGate
from .adapters.simulation import (
    FakeCentralApi,
    FakeMessageBus,
    SimulatedArduinoTransport,
    SystemClock,
)
from .application.catch_up_coordinator import CatchUpCoordinator
from .application.automation_feed import AutomationFeedCoordinator
from .application.automation_runner import AutomationRunner
from .application.control_policy_feed import ControlPolicyFeedCoordinator
from .application.command_coordinator import CommandCoordinator
from .application.desktop_command_ingress import DesktopCommandIngress
from .application.local_snapshot_source import EdgeLocalSnapshotSource
from .application.mqtt_consumer import MqttMessageBusSession
from .application.mqtt_ingress import MqttIntentIngress
from .application.physical_session import PhysicalSession
from .application.smart_rule_runner import SmartRuleRunner
from .application.smart_rule_feed import SmartRuleFeedCoordinator
from .application.sync_coordinator import SyncCoordinator
from .application.sync_v1_mapper import SyncV1EventMapper
from .application.telemetry_maintenance import TelemetryRetentionMaintenance
from .backoff import ExponentialBackoff
from .bootstrap import EdgeResources
from .domain.errors import ConfigurationError
from .health import ComponentState
from .lifecycle import AdapterSupervisor
from .local_read_runtime import LocalReadWorker
from .ports.central_api import CentralApi
from .ports.message_bus import MessageBus
from .runtime import (
    CatchUpWorker,
    CommandRecoveryWorker,
    EdgeRuntime,
    MqttRecoveryWorker,
    RuntimeComponent,
    SmartRuleWorker,
    SyncWorker,
)


@dataclass(frozen=True)
class RuntimeAssembly:
    runtime: EdgeRuntime
    physical_link: PhysicalLink | None
    message_bus: MessageBus | None
    mqtt_ingress: MqttIntentIngress | None
    central_api: CentralApi | None
    local_read: LocalReadWorker | None = None


def compose_simulated_runtime(resources: EdgeResources) -> RuntimeAssembly:
    """Compose verified adapters; unimplemented real selections fail closed."""
    config = resources.config
    selected = {
        "serial": config.serial_adapter,
        "message_bus": config.message_bus_adapter,
        "central_api": config.central_api_adapter,
    }
    allowed = {
        "serial": {"fake", "disabled"},
        "message_bus": {"fake", "disabled", "mqtt"},
        "central_api": {"fake", "disabled", "https"},
    }
    unsupported = {
        name for name, value in selected.items() if value not in allowed[name]
    }
    if unsupported:
        raise ConfigurationError(
            "selected real Edge adapters are not implemented: " + ",".join(sorted(unsupported))
        )

    clock = SystemClock()
    components: dict[str, RuntimeComponent] = {}
    link: PhysicalLink | None = None
    command_ingress: DesktopCommandIngress | None = None
    coordinator = None
    if config.serial_adapter == "fake":
        transport = SimulatedArduinoTransport()
        session = PhysicalSession(
            str(uuid4()),
            clock=clock,
            codec=ProtocolV1Codec(),
            session_id_factory=lambda: str(uuid4()),
        )
        link = PhysicalLink(transport=transport, session=session, store=resources.store)
        components["serial"] = AdapterSupervisor(
            component="serial",
            adapter=link,
            clock=clock,
            health=resources.health,
            backoff=_backoff(resources),
            after_connect=link.handshake,
        )
        coordinator = CommandCoordinator(
            serial=link, store=resources.store, session=session,
            device_key=config.device_id, site_key=config.site_id,
        )
        command_ingress = DesktopCommandIngress(coordinator)
        components["command-recovery"] = CommandRecoveryWorker(
            coordinator=coordinator, link=link, clock=clock,
            calendar_runner=AutomationRunner(store=resources.store, coordinator=coordinator,
                clock=clock, site_key=config.site_id, device_key=config.device_id),
        )
        components["smart-rules"] = SmartRuleWorker(
            runner=SmartRuleRunner(
                store=resources.store,
                coordinator=coordinator,
                clock=clock,
            ),
            clock=clock,
        )
    else:
        resources.health.update("serial", ComponentState.OFFLINE, "SERIAL_DISABLED")

    message_bus: MessageBus | None = None
    mqtt_ingress: MqttIntentIngress | None = None
    if config.message_bus_adapter == "fake":
        message_bus = FakeMessageBus()
    elif config.message_bus_adapter == "mqtt":
        from .adapters.mqtt import PahoMqttMessageBus

        message_bus = PahoMqttMessageBus(config)

    if message_bus is not None or config.central_api_adapter != "disabled":
        mqtt_ingress = MqttIntentIngress(
            store=resources.store,
            site_key=config.site_id,
            device_key=config.device_id,
            command_ingress=command_ingress,
        )
    if message_bus is not None:
        assert mqtt_ingress is not None
        components["message-bus"] = AdapterSupervisor(
            component="message_bus",
            adapter=MqttMessageBusSession(
                bus=message_bus, ingress=mqtt_ingress, store=resources.store
            ),
            isolate_permanent_failure=True,
            clock=clock,
            health=resources.health,
            backoff=_backoff(resources),
            operation_timeout_seconds=(
                config.mqtt_connect_timeout_seconds + 1
                if config.message_bus_adapter == "mqtt"
                else 3.0
            ),
        )
    if mqtt_ingress is not None and command_ingress is not None:
        components["mqtt-recovery"] = MqttRecoveryWorker(
            ingress=mqtt_ingress, clock=clock
        )

    api: CentralApi | None = None
    if config.central_api_adapter == "fake":
        api = FakeCentralApi()
    elif config.central_api_adapter == "https":
        from .adapters.https import HttpsCentralApi

        api = HttpsCentralApi(config)
    if api is not None:
        assert mqtt_ingress is not None
        components["central-api"] = AdapterSupervisor(
            component="central_api",
            adapter=api,
            isolate_permanent_failure=True,
            clock=clock,
            health=resources.health,
            backoff=_backoff(resources),
        )
        components["sync"] = SyncWorker(
            retention=(TelemetryRetentionMaintenance(store=resources.store,
                site_key=config.site_id, device_key=config.device_id, clock=clock,
                time_gate=SystemdRetentionTimeGate(clock), run_serialized=link.run_store_maintenance)
                if link is not None else None),
            coordinator=SyncCoordinator(
                store=resources.store,
                central_api=api,
                mapper=SyncV1EventMapper(
                    store=resources.store,
                    site_key=config.site_id,
                    device_key=config.device_id,
                ),
                clock=clock,
                jitter_ratio=config.retry.jitter_ratio,
            ),
            clock=clock,
            health=resources.health,
        )
        components["catch-up"] = CatchUpWorker(
            health=resources.health, health_component='command_feed',
            coordinator=CatchUpCoordinator(
                store=resources.store,
                central_api=api,
                ingress=mqtt_ingress,
                site_key=config.site_id,
                device_key=config.device_id,
            ),
            clock=clock,
            backoff=_sync_backoff(resources),
        )
        components["smart-rule-feed"] = CatchUpWorker(
            health=resources.health, health_component='policy_feed',
            coordinator=ControlPolicyFeedCoordinator(
                smart_rules=SmartRuleFeedCoordinator(store=resources.store, central_api=api),
                automations=AutomationFeedCoordinator(store=resources.store, central_api=api, clock=clock),
            ),
            clock=clock,
            backoff=_sync_backoff(resources),
            interval_ms=10_000,
        )
    local_read = None
    if config.local_read is not None or config.local_admin is not None:
        local_read = LocalReadWorker(config=config.local_read, store=resources.store,
            admin_config=config.local_admin, coordinator=coordinator,
            camera_config=config.local_camera_auth, site_key=config.site_id, device_key=config.device_id,
            clock=clock, health=resources.health,
            source=EdgeLocalSnapshotSource(store=resources.store,
                session=link.session if link is not None else None, physical=link,
                clock=clock, freshness_ms=5_000))
        components["local-read"] = local_read
    return RuntimeAssembly(
        runtime=EdgeRuntime(resources=resources, components=components),
        physical_link=link,
        message_bus=message_bus,
        mqtt_ingress=mqtt_ingress,
        central_api=api,
        local_read=local_read,
    )


def _backoff(resources: EdgeResources) -> ExponentialBackoff:
    retry = resources.config.retry
    return ExponentialBackoff(
        retry.initial_ms, retry.maximum_ms, retry.jitter_ratio, random.random
    )


def _sync_backoff(resources: EdgeResources) -> ExponentialBackoff:
    return ExponentialBackoff(
        1_000, 300_000, resources.config.retry.jitter_ratio, random.random
    )
