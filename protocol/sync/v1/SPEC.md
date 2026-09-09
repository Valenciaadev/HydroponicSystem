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

This contract does not make HTTP 202, MQTT PUBACK, or `command.accepted` a
physical completion ACK. Only validated completion evidence may advance the
central command to acknowledged.
