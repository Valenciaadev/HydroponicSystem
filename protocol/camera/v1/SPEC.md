# HydroBox Camera Session Protocol v1

Status: **ACCEPTED / SOFTWARE CONTRACT**
Media/hardware deployment: **PENDING / GATED**

## Purpose

Provide authenticated, short-lived access to live HydroBox video without
publishing the Edge device, a fixed URL, or a permanent camera credential.

## Roles and transport

- `hydrobox-edge-camera` publishes one site stream to the university relay by
  WebRTC WHIP over HTTPS.
- Desktop, Web, and Mobile consume it from the relay by WebRTC WHEP over HTTPS.
- The central API authorizes `camera:read`, site scope, session limits, and
  expiry. Initial role mapping is Admin/Operator only; Viewer is denied.
- The relay/SFU/TURN is a deployment component. It is not Laravel, MQTT, the
  Core database, or the physical-control Edge process.

## Client control plane

```http
POST /api/v1/sites/{site_key}/camera-sessions
Authorization: Bearer <human access token>
Idempotency-Key: <uuid>
```

Successful response (`201`) fields:

```json
{
  "session_uuid": "uuid",
  "site_key": "logical-site-key",
  "transport": "webrtc-whep",
  "status": "requested",
  "playback_url": "https://relay.example.invalid/whep/<opaque-resource>",
  "access_token": "<ephemeral-secret>",
  "expires_at": "RFC3339 UTC"
}
```

`access_token` is returned once, remains in memory only, is never logged or
cached, and is scoped to the session, site, WHEP audience, and expiry.

```http
DELETE /api/v1/sites/{site_key}/camera-sessions/{session_uuid}
Authorization: Bearer <human access token>
```

Close is idempotent. Logout, user suspension, site-access removal, expiry, and
client lifecycle termination also revoke the session.

## Edge demand plane

The camera process polls over the existing authenticated Edge HTTPS boundary.
When at least one authorized session is active, the API supplies an ephemeral
WHIP publish grant:

```json
{
  "active_sessions": 1,
  "transport": "webrtc-whip",
  "publish_url": "https://relay.example.invalid/whip/<opaque-resource>",
  "access_token": "<ephemeral-secret>",
  "expires_at": "RFC3339 UTC"
}
```

Zero demand contains no URL or token and requires deterministic camera/publisher
shutdown. Edge never persists or logs the grant.

## State

Camera process: `disabled | unavailable | starting | ready | degraded | stopping`.

Client session:

```text
requested -> connecting -> live -> reconnecting -> live
     |            |          |           |
     +------------+----------+-----------+-> failed | expired | closed
```

HTTP success only confirms authorization/session creation. It never proves a
live frame. A client displays `live` only from media-plane evidence.

## Safety and privacy invariants

- HTTPS/WSS and DTLS-SRTP only; no cleartext downgrade.
- No recording or frame persistence by default.
- One physical capture owner; camera process is separate from Edge core.
- Bounded latest-frame buffer; slow consumers drop old frames instead of
  blocking capture or growing memory.
- A failed/expired/revoked grant cannot restart a closed session.
- Tokens, SDP, frames, and full URLs are excluded from logs/metrics.
- Hardware absence or media failure cannot affect serial, Automation, commands,
  sync, or Arduino safety.

## Versioning

The operation paths, transport identifiers, states, and security semantics are
v1. Adding another media transport is additive only when clients can negotiate
it; changing these meanings requires a new version.
