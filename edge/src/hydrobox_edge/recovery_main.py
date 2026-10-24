"""Explicit local sudo tool. Never opens SQLite or starts/stops Edge."""
import argparse
from dataclasses import asdict
import getpass
import json
import os
import sys
import warnings

from .adapters.local_admin_client import LocalAdminClient, LocalAdminError
from .domain.local_recovery import password_bytes


class _SafeParser(argparse.ArgumentParser):
    def error(self, message):
        # An unsupported --password argument must not echo its value.
        self.exit(2, "Argumentos no válidos. Usa --help; no se aceptan contraseñas como argumento.\n")


def main(argv=None):
    parser = _SafeParser(prog="hydrobox-edge-recovery")
    parser.add_argument("operation", choices=("status", "init", "rotate"))
    parser.add_argument("--socket", required=True)
    parser.add_argument("--server-uid", required=True, type=int)
    args = parser.parse_args(argv)
    client = None
    try:
        if sys.platform != "linux" or getattr(os, "geteuid", lambda: -1)() != 0:
            raise LocalAdminError("denied")
        client = LocalAdminClient(args.socket, args.server_uid)
        generation = client.status()  # peer/path/server checked BEFORE any prompt
        if args.operation == "status":
            print(json.dumps({"provisioned": generation is not None, "generation": generation}))
            return 0
        if (args.operation == "init") != (generation is None):
            raise LocalAdminError("conflict")
        if not sys.stdin.isatty() or not sys.stderr.isatty():
            raise LocalAdminError("denied")
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            password = getpass.getpass("Nueva contraseña de recuperación: ")
            try:
                password_bytes(password)
                confirmation = getpass.getpass("Confirma la contraseña: ")
                if password != confirmation:
                    raise ValueError("password confirmation differs")
                confirmation = None
                receipt = client.provision(password, expected_generation=generation)
            finally:
                password = confirmation = None
        print(json.dumps({"status": "confirmed", **asdict(receipt)}))
        return 0
    except (LocalAdminError, ValueError, OSError, EOFError, getpass.GetPassWarning) as error:
        code = error.code if isinstance(error, LocalAdminError) else "unavailable"
        print("No se confirmó el cambio: " + code + ". No reintentes a ciegas; consulta status.", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Operación interrumpida; si fue enviada, comprueba status antes de repetir.", file=sys.stderr)
        return 130
    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    raise SystemExit(main())
