"""Explicit non-secret local recovery settings; no endpoint auto-discovery."""
from dataclasses import dataclass
from pathlib import PurePosixPath
import re


@dataclass(frozen=True)
class LocalReadConfig:
    socket_path: str
    server_uid: int

    def __post_init__(self):
        if (type(self.socket_path) is not str or not self.socket_path.startswith("/")
                or "\0" in self.socket_path or "\\" in self.socket_path
                or ".." in PurePosixPath(self.socket_path).parts
                or type(self.server_uid) is not int or not 0 <= self.server_uid <= 0x7FFFFFFF):
            raise ValueError("Configuración de recuperación local inválida.")
        try:
            if len(self.socket_path.encode("utf-8")) >= 108:
                raise ValueError
        except (ValueError, UnicodeError):
            raise ValueError("Configuración de recuperación local inválida.") from None

    @classmethod
    def from_environment(cls, environ):
        path = environ.get("HYDROBOX_LOCAL_READ_SOCKET", "")
        uid = environ.get("HYDROBOX_LOCAL_READ_SERVER_UID", "")
        if path == uid == "":
            return None
        if type(uid) is not str or not re.fullmatch(r"0|[1-9][0-9]{0,9}", uid):
            raise ValueError("Completa la ruta y el UID esperado del servicio local.")
        return cls(path, int(uid))
