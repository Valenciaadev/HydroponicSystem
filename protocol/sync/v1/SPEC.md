# HydroBox HTTPS Sync Contract v1

Status: **IMPLEMENTATION IN PROGRESS**

This directory is the machine-readable, transport-neutral contract for durable
Edge-to-server synchronization. The authoritative functional rationale,
receipt behavior, retry policy, retention, and command catch-up rules live in
`docs/project/SYNC_OFFLINE_DESIGN.md`.

`contract.schema.json` validates the closed batch/event shape. Semantic rules
that JSON Schema cannot express are also mandatory:

- `source_key` equals the authenticated `device_key`;
- event UUIDs are unique and `source_sequence` strictly increases per batch;
- aggregate keys match their UUID/key inside each specialized payload;
- telemetry sensor/unit pairs are canonical and a `complete` batch contains all
  six canonical sensors exactly once;
- receipt timestamps inside receipt events equal `occurred_at`;
- a device health aggregate equals the authenticated source device.

The Python Edge validator is `hydrobox_edge.domain.sync_v1`. Server-side PHP
validation must accept and reject every case in `fixtures/golden_batches.json`
before the HTTP endpoint is considered compatible.

## Pre-dispatch command rejection (Core 10 required)

`command.rejected` reports a durable Edge admission decision, without physical
acceptance, uptime or an ACK. Its closed payload contains `command_uuid`,
`actuator_key` (water_pump/led_lamp/fan), the ORIGINAL `authority_change_uuid`,
`reason` and `rejected_at`. Correlation equals the command UUID, causation is null,
and rejected_at is the same instant as occurred_at. Only authority_conflict and
message_expired are allowed. The server projects them to failed/
CONTROL_AUTHORITY_CONFLICT and expired/COMMAND_EXPIRED_BEFORE_DISPATCH.

The original central reversible set_state command and immutable scoped snapshot
must exist. Rejection cannot precede its request; expiration cannot precede its
original expiry. Current authority heads do not reinterpret historical decisions.
Physical acceptance/completion conflicts explicitly. Existing terminal causes and
times remain unchanged. Projection, event and receipt use the same transaction;
retries preserve original identities and do not reproject. Desired/reported state
and availability are unaffected. The nine original event payloads remain closed.

Install/verify Core10 and the compatible receiver before publishing this event.
Core9's SQL CHECK rejects it. No downgrade to command.failed or fabricated uptime
is permitted. This extension alone does not activate a human v2 writer, physical
dispatch, local WRITE or automatic authority timers. Edge production/recovery is
implemented in the existing inbox/journal/outbox/Sync transaction/owner. New
decisions retain their original clock; older terminal rows use the original
journal time and generation. Selection excludes v1, received and already queued
decisions before LIMIT. Missing/corrupt evidence fails explicitly without a fake
rejection or physical ACK. Mapper rechecks original bytes/hash, identity, decision
and absence of a physical command. Event identity and per-event receipts survive
restart/response loss; terminal rejected receipts are retained, not recreated.
SQLite Edge remains version9; physical v2 handoff/WRITE remain inactive.

This contract does not make HTTP 202, MQTT PUBACK, or `command.accepted` a
physical completion ACK. Only validated completion evidence may advance the
central command to acknowledged.
