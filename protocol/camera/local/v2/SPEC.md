# Local MEDIA admission v2

Additive normal human API admission on the existing Linux Unix MEDIA endpoint.
The binary frame header remains v1; recovery watch1 remains unchanged. Neither
side may negotiate an API failure into recovery. No URL or bearer comes from
the peer. Scope/origin/UID are explicitly provisioned by the operator.

The endpoint first checks the client SO_PEERCRED UID against the configured
allowlist. Before sending anything, Desktop checks the socket ownership/mode,
parent directories and server SO_PEERCRED against the configured camera UID.

All messages are one ASCII JSON object plus newline, maximum4096bytes, duplicate
keys/NaN/extra fields rejected. `v` must be integer2, never boolean. Message flow:

```json
{"v":2,"op":"challenge"}
```

Camera generates a fresh256-bit random challenge per connection and responds:

```json
{"v":2,"op":"challenge","boot_id":"<canonical-host-boot-UUID>","site_key":"<configured-site>","device_key":"<configured-device>","challenge":"<64-lowercase-hex>","deadline_ms":123456789}
```

`deadline_ms` is floor(host-monotonic-seconds*1000)+30000. Desktop and camera
must share the host boot/monotonic namespace. Desktop validates scope/boot and
0<remaining<=30000ms before using its existing human API identity to request a
proof from the configured HTTPS API. It sends on the SAME Unix connection:

```json
{"v":2,"op":"watch","challenge":"<same-64-lowercase-hex>","grant":"api-lcam-grant-1.<opaque-Laravel-envelope>"}
```

Grant maximum3072characters, prefix exact, remaining ASCII base64 alphabet.
Camera checks nonce equality before HTTPS verification. Handshake is bounded
by its original deadline, four total clients including pending/recovery. One
proof admission per connection; extra input, EOF or restart retires the channel.
Replaying an old proof with a new nonce must fail central authenticated binding.

HTTPS contracts live in Web/docs/api/LOCAL_CAMERA_GRANTS.md. Verification has
fixed origin/path, verified CA/hostname, no redirects/proxy/bearer, buffers4096
and250ms whole-exchange limit. Leases are maximum1000ms from request START,
renewed at500ms. Never grant a fresh1000ms upon delayed response. Closing a
channel removes its lease even while a request is pending. Recovery authorization
has its existing independent Unix owner and is not serialized behind HTTP.

After admission, the existing length-prefixed header1 + H264 AnnexB frame stream
is used, with original monotonic lease deadlines. Decode/UI cannot prolong a
frame by consuming it later. No changed cultivation, capture or shutdown owner.
