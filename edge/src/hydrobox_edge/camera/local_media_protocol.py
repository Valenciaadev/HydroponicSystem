"""Pure bounded local H264 framing. No socket, decoder or auth is constructed.

Only for trusted peers on the SAME Linux host/boot/time namespace. Deadline is
absolute monotonic milliseconds, never receive time + TTL. A transport must
authenticate peers first and gate delivery again after I/O and native decoding.
"""
from datetime import datetime
import json
import re
import struct
from uuid import UUID


MAX_HEADER = 512
MAX_PAYLOAD = 2 * 1024 * 1024
MAX_AUTH = 4096
API_HANDSHAKE_MS = 30_000
_KEYS = frozenset({'v', 'codec', 'sequence', 'captured_at', 'bytes', 'deadline_ms',
                   'boot_id', 'site_key', 'device_key'})
_KEY = re.compile(r'[a-z][a-z0-9_-]{2,63}\Z')
_UTC = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z\Z')


class InvalidLocalFrame(ValueError):
    def __init__(self):
        super().__init__('invalid local camera frame')


def header_length(prefix):
    if type(prefix) is not bytes or len(prefix) != 4:
        raise InvalidLocalFrame()
    length = struct.unpack('!I', prefix)[0]
    if not 1 <= length <= MAX_HEADER:
        raise InvalidLocalFrame()
    return length


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise InvalidLocalFrame()
        result[key] = value
    return result


def _constant(_):
    raise InvalidLocalFrame()


def _deadline(header, now_ms):
    deadline = header.get('deadline_ms')
    if (type(now_ms) is not int or now_ms < 0 or type(deadline) is not int
            or not 0 < deadline - now_ms <= 1000 or deadline > 2**63-1):
        raise InvalidLocalFrame()


def _validate(header, *, boot_id, site_key, device_key, now_ms):
    try:
        if (type(header) is not dict or set(header) != _KEYS
                or type(header['v']) is not int or header['v'] != 1 or header['codec'] != 'h264-annexb'
                or type(header['sequence']) is not int or not 0 <= header['sequence'] <= 2**63-1
                or type(header['bytes']) is not int or not 1 <= header['bytes'] <= MAX_PAYLOAD
                or type(header['boot_id']) is not str or str(UUID(header['boot_id'])) != header['boot_id']
                or header['boot_id'] != boot_id
                or any(type(header[k]) is not str or not _KEY.fullmatch(header[k]) for k in ('site_key', 'device_key'))
                or (header['site_key'], header['device_key']) != (site_key, device_key)
                or type(header['captured_at']) is not str or not _UTC.fullmatch(header['captured_at'])):
            raise InvalidLocalFrame()
        datetime.fromisoformat(header['captured_at'][:-1]+'+00:00')
        _deadline(header, now_ms)
    except (ValueError, TypeError, OverflowError):
        raise InvalidLocalFrame() from None
    return header


def decode_header(wire, **context):
    try:
        if type(wire) is not bytes or not 1 <= len(wire) <= MAX_HEADER:
            raise InvalidLocalFrame()
        header = json.loads(wire.decode('ascii'), object_pairs_hook=_pairs, parse_constant=_constant)
        return _validate(header, **context)
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise InvalidLocalFrame() from None


def encode_header(header, **context):
    try:
        _validate(header, **context)
        wire = json.dumps(header, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode('ascii')
        if not 1 <= len(wire) <= MAX_HEADER:
            raise InvalidLocalFrame()
        return struct.pack('!I', len(wire)) + wire
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise InvalidLocalFrame() from None


def validate_payload(header, payload, *, now_ms):
    """Called AFTER transport read; it does not parse or bless the H264 stream."""
    if (type(header) is not dict or type(header.get('bytes')) is not int
            or not 1 <= header['bytes'] <= MAX_PAYLOAD or type(payload) is not bytes
            or len(payload) != header['bytes']):
        raise InvalidLocalFrame()
    _deadline(header, now_ms)


def decode_watch(wire):
    """The kernel peer, not this document, supplies the viewer's identity."""
    try:
        if type(wire) is not bytes or not 1 <= len(wire) <= MAX_HEADER or not wire.endswith(b'\n'):
            raise InvalidLocalFrame()
        request = json.loads(wire.decode('ascii'), object_pairs_hook=_pairs, parse_constant=_constant)
        if (type(request) is not dict or set(request) != {'v', 'op', 'ticket'}
                or type(request['v']) is not int or request['v'] != 1 or request['op'] != 'watch'
                or type(request['ticket']) is not str
                or re.fullmatch(r'lcam-ticket-1\.[0-9a-f]{64}', request['ticket']) is None):
            raise InvalidLocalFrame()
        return request['ticket']
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise InvalidLocalFrame() from None


def encode_watch(ticket):
    try:
        wire = (json.dumps({'v': 1, 'op': 'watch', 'ticket': ticket}, ensure_ascii=True,
                           allow_nan=False, separators=(',', ':')) + '\n').encode('ascii')
        decode_watch(wire)
        return wire
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise InvalidLocalFrame() from None


def _api_document(wire, keys, operation):
    try:
        if (type(wire) is not bytes or not 1 <= len(wire) <= MAX_AUTH
                or not wire.endswith(b'\n')):
            raise InvalidLocalFrame()
        value = json.loads(wire.decode('ascii'), object_pairs_hook=_pairs, parse_constant=_constant)
        if (type(value) is not dict or set(value) != {'v', 'op'} | set(keys)
                or type(value['v']) is not int or value['v'] != 2 or value['op'] != operation):
            raise InvalidLocalFrame()
        return value
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise InvalidLocalFrame() from None


def _api_wire(value):
    return (json.dumps(value, ensure_ascii=True, allow_nan=False,
                       separators=(',', ':')) + '\n').encode('ascii')


def encode_api_hello():
    return b'{"v":2,"op":"challenge"}\n'


def decode_initial(wire):
    """Watch1 is unchanged; API admission requires a distinct explicit handshake."""
    try:
        return 'recovery', decode_watch(wire)
    except InvalidLocalFrame:
        _api_document(wire, (), 'challenge')
        return 'api', None


def decode_api_challenge(wire, *, boot_id, site_key, device_key, now_ms):
    value = _api_document(wire, ('boot_id', 'site_key', 'device_key', 'challenge', 'deadline_ms'), 'challenge')
    try:
        if (type(value['boot_id']) is not str or str(UUID(value['boot_id'])) != value['boot_id']
                or value['boot_id'] != boot_id
                or any(type(value[k]) is not str or not _KEY.fullmatch(value[k]) for k in ('site_key', 'device_key'))
                or (value['site_key'], value['device_key']) != (site_key, device_key)
                or type(value['challenge']) is not str or re.fullmatch(r'[0-9a-f]{64}', value['challenge']) is None
                or type(now_ms) is not int or now_ms < 0 or type(value['deadline_ms']) is not int
                or not 0 < value['deadline_ms']-now_ms <= API_HANDSHAKE_MS):
            raise InvalidLocalFrame()
    except (ValueError, TypeError):
        raise InvalidLocalFrame() from None
    return value


def encode_api_challenge(challenge, *, boot_id, site_key, device_key, now_ms):
    value = {'v': 2, 'op': 'challenge', 'boot_id': boot_id, 'site_key': site_key,
             'device_key': device_key, 'challenge': challenge, 'deadline_ms': now_ms+API_HANDSHAKE_MS}
    wire = _api_wire(value)
    decode_api_challenge(wire, boot_id=boot_id, site_key=site_key, device_key=device_key, now_ms=now_ms)
    return wire


def decode_api_watch(wire, *, challenge):
    value = _api_document(wire, ('challenge', 'grant'), 'watch')
    if (type(value['challenge']) is not str or re.fullmatch(r'[0-9a-f]{64}', value['challenge']) is None
            or value['challenge'] != challenge
            or type(value['grant']) is not str or len(value['grant']) > 3072
            or re.fullmatch(r'api-lcam-grant-1\.[A-Za-z0-9+/=]{32,}', value['grant']) is None):
        raise InvalidLocalFrame()
    return value['grant']


def encode_api_watch(challenge, grant):
    wire = _api_wire({'v': 2, 'op': 'watch', 'challenge': challenge, 'grant': grant})
    decode_api_watch(wire, challenge=challenge)
    return wire
