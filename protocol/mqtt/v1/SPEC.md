# HydroBox MQTT transport v1

Estado: **ACCEPTED / CONTRACT IMPLEMENTATION**

El contrato transporta exclusivamente intents backend→Edge. La raíz es:

```text
hydrobox/v1/sites/{site_key}/devices/{device_key}
```

Topics v1:

- `{root}/commands`
- `{root}/dosing-requests`

Ambos usan MQTT 3.1.1 sobre TLS, QoS 1 y `retained=false`. PUBACK significa
aceptación del broker, no recepción Edge ni ACK Arduino. Los hechos durables
Edge→servidor pertenecen a HTTPS sync HD-012.

`contract.schema.json` define los objetos cerrados y
`fixtures/golden_messages.json` es el corpus compartido. Además del schema, cada
codec debe comprobar:

1. máximo 65,536 bytes UTF-8;
2. topic exacto y keys coincidentes con el envelope;
3. `message_id == correlation_id == command_uuid|request_uuid`;
4. `expires_at > occurred_at` y rechazo cuando `expires_at <= now`;
5. relación canónica nutriente↔actuador;
6. duplicate idéntico idempotente y UUID con otra semántica conflictivo.

Retries reutilizan exactamente topic, payload serializado y `message_id`.
Secrets, pins, puertos seriales, calibración y aliases legacy están prohibidos.
