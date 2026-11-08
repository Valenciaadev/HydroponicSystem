"""Closed camera authorization v1. No media, human login or actuator commands.

UID in consume is supplied only by the trusted camera service from SO_PEERCRED
of its MEDIA peer. An adapter must verify that service before decoding requests.
These codecs alone confer no permission and create no listener.
"""
import json
import re


MAX_BYTES = 4096
SCOPE = 'camera.local.read'
_ID = re.compile(r'[A-Za-z0-9_-]{1,64}\Z')
_KEY = re.compile(r'[a-z][a-z0-9_-]{2,63}\Z')
_FIELDS = {
    'consume': {'ticket', 'viewer_uid', 'site_key', 'device_key'},
    'renew': {'lease'},
    'release': {'lease'},
}
_ERRORS = frozenset({'denied', 'busy', 'unavailable', 'invalid_request', 'timeout'})


class InvalidCameraDocument(ValueError):
    def __init__(self):
        super().__init__('invalid local camera authorization document')


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise InvalidCameraDocument()
        result[key] = value
    return result


def _constant(_):
    raise InvalidCameraDocument()


def _document(wire):
    try:
        if type(wire) is not bytes or not 1 <= len(wire) <= MAX_BYTES or not wire.endswith(b'\n'):
            raise ValueError
        value = json.loads(wire.decode('utf-8'), object_pairs_hook=_pairs, parse_constant=_constant)
        if (type(value) is not dict or type(value.get('v')) is not int or value['v'] != 1
                or type(value.get('id')) is not str or not _ID.fullmatch(value['id'])):
            raise ValueError
        return value
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise InvalidCameraDocument() from None


def _opaque(value, kind):
    return type(value) is str and re.fullmatch(r'lcam-' + kind + r'-1\.[0-9a-f]{64}', value) is not None


def _scope(value):
    return type(value) is str and _KEY.fullmatch(value) is not None


def decode_auth_request(wire):
    request = _document(wire)
    operation = request.get('op')
    if (type(operation) is not str or operation not in _FIELDS
            or set(request) != {'v', 'id', 'op'} | _FIELDS[operation]):
        raise InvalidCameraDocument()
    if operation == 'consume':
        if (not _opaque(request['ticket'], 'ticket')
                or type(request['viewer_uid']) is not int or not 0 <= request['viewer_uid'] < 2**32
                or not _scope(request['site_key']) or not _scope(request['device_key'])):
            raise InvalidCameraDocument()
    elif not _opaque(request['lease'], 'lease'):
        raise InvalidCameraDocument()
    return request


def _response(document, operation):
    if type(operation) is not str or operation not in _FIELDS or type(document.get('ok')) is not bool:
        raise InvalidCameraDocument()
    if document['ok']:
        if set(document) != {'v', 'id', 'ok', 'data'} or type(document['data']) is not dict:
            raise InvalidCameraDocument()
        data = document['data']
        if operation == 'release':
            if data:
                raise InvalidCameraDocument()
        elif (set(data) != {'lease', 'scope', 'site_key', 'device_key', 'valid_for_ms'}
                or not _opaque(data['lease'], 'lease') or data['scope'] != SCOPE
                or not _scope(data['site_key']) or not _scope(data['device_key'])
                or type(data['valid_for_ms']) is not int or not 1 <= data['valid_for_ms'] <= 1000):
            raise InvalidCameraDocument()
    elif (set(document) != {'v', 'id', 'ok', 'error'} or type(document['error']) is not dict
            or set(document['error']) != {'code'} or type(document['error']['code']) is not str
            or document['error']['code'] not in _ERRORS):
        raise InvalidCameraDocument()
    return document


def decode_auth_response(wire, *, correlation, operation, site_key, device_key):
    response = _response(_document(wire), operation)
    if response['id'] != correlation:
        raise InvalidCameraDocument()
    if response['ok'] and operation != 'release':
        data = response['data']
        if (data['site_key'], data['device_key']) != (site_key, device_key):
            raise InvalidCameraDocument()
    return response


def _wire(document):
    try:
        wire = (json.dumps(document, allow_nan=False, ensure_ascii=True, separators=(',', ':')) + '\n').encode('ascii')
        _document(wire)
        return wire
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise InvalidCameraDocument() from None


def encode_auth_request(document):
    wire = _wire(document)
    decode_auth_request(wire)
    return wire


def encode_auth_response(document, *, operation):
    wire = _wire(document)
    _response(_document(wire), operation)
    return wire
