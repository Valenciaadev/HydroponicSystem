import os
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(
    PROJECT_ROOT / ".env",
    override=False,
)


DB_HOST = os.environ.get(
    "HYDROBOX_DB_HOST",
    "127.0.0.1",
)

DB_PORT = int(
    os.environ.get(
        "HYDROBOX_DB_PORT",
        "3306",
    )
)

DB_USER = os.environ.get(
    "HYDROBOX_DB_USER",
    "hydro",
)

DB_PASSWORD = os.environ.get(
    "HYDROBOX_DB_PASSWORD",
)

LEGACY_DB_NAME = os.environ.get(
    "HYDROBOX_DB_NAME",
    "hydrophonic_sys",
)

V2_DB_NAME = "hydrobox"


def connect_db(database_name=None):
    """
    Open a MariaDB connection.

    During the DB v2 transition, callers that do not specify a
    database continue using the legacy Desktop schema.

    New repositories must use connect_v2_db().
    """
    if not DB_PASSWORD:
        print(
            "ERROR de base de datos: "
            "HYDROBOX_DB_PASSWORD no está configurada."
        )
        return None

    target_database = (
        database_name
        if database_name is not None
        else LEGACY_DB_NAME
    )

    try:
        return mysql.connector.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=target_database,
            use_pure=(os.name == "nt"),
            connection_timeout=5,
        )

    except mysql.connector.Error as error:
        print(
            "ERROR al conectar a "
            f"{target_database}: {error}"
        )
        return None


def connect_v2_db():
    """
    Open a connection to the canonical HydroBox DB v2 schema.

    Every DB v2 session uses UTC explicitly so MariaDB temporal
    defaults do not depend on the host operating-system timezone.
    """
    connection = connect_db(V2_DB_NAME)

    if connection is None:
        return None

    cursor = None

    try:
        cursor = connection.cursor()
        cursor.execute("SET time_zone = '+00:00'")
        return connection

    except mysql.connector.Error as error:
        print(
            "ERROR al configurar la sesión UTC "
            f"de HydroBox DB v2: {error}"
        )
        connection.close()
        return None

    finally:
        if cursor is not None:
            cursor.close()