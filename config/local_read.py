"""Explicit non-secret local recovery settings; no endpoint auto-discovery."""
from dataclasses import dataclass
from pathlib import PurePosixPath
import re


@dataclass(frozen=True)
class LocalReadConfig:
    socket_path: str
    server_uid: int
    camera_socket_path: str | None = None
    camera_server_uid: int | None = None
    policies_enabled: bool = False

    def __post_init__(self):
        _endpoint(self.socket_path, self.server_uid)
        if type(self.policies_enabled) is not bool:
            raise ValueError('La lectura local de políticas requiere una opción explícita.')
        if self.camera_socket_path is not None or self.camera_server_uid is not None:
            _endpoint(self.camera_socket_path, self.camera_server_uid)
            if self.camera_socket_path == self.socket_path or self.camera_server_uid == self.server_uid:
                raise ValueError('La cámara requiere su propio endpoint y UID de servicio.')

    @property
    def camera_enabled(self):
        return self.camera_socket_path is not None

    @classmethod
    def from_environment(cls, environ):
        path = environ.get("HYDROBOX_LOCAL_READ_SOCKET", "")
        uid = environ.get("HYDROBOX_LOCAL_READ_SERVER_UID", "")
        camera_path = environ.get('HYDROBOX_LOCAL_CAMERA_SOCKET', '')
        camera_uid = environ.get('HYDROBOX_LOCAL_CAMERA_SERVER_UID', '')
        policies = environ.get('HYDROBOX_LOCAL_POLICIES_ENABLED', '0')
        if policies not in ('0', '1'):
            raise ValueError('HYDROBOX_LOCAL_POLICIES_ENABLED debe ser 0 o 1.')
        if path == uid == camera_path == camera_uid == "" and policies == '0':
            return None
        if type(uid) is not str or not re.fullmatch(r"0|[1-9][0-9]{0,9}", uid):
            raise ValueError("Completa la ruta y el UID esperado del servicio local.")
        if camera_path == camera_uid == '':
            return cls(path, int(uid), policies_enabled=policies == '1')
        if type(camera_uid) is not str or not re.fullmatch(r'0|[1-9][0-9]{0,9}', camera_uid):
            raise ValueError('Completa la ruta y el UID esperado del servicio de cámara local.')
        return cls(path, int(uid), camera_path, int(camera_uid), policies_enabled=policies == '1')


def _endpoint(path, uid):
    if (type(path) is not str or not path.startswith("/")
            or "\0" in path or "\\" in path
            or ".." in PurePosixPath(path).parts
            or type(uid) is not int or not 0 <= uid <= 0x7FFFFFFF):
        raise ValueError("Configuración de recuperación local inválida.")
    try:
        if len(path.encode("utf-8")) >= 108:
            raise ValueError
    except (ValueError, UnicodeError):
        raise ValueError("Configuración de recuperación local inválida.") from None
