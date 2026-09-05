import os

import mysql.connector
from config.database import (
    DatabaseConfigurationError,
    read_database_settings,
)


def connect_v2_db():
    """
    Open a connection to the canonical HydroBox DB v2 schema.

    Every DB v2 session uses UTC explicitly so MariaDB temporal
    defaults do not depend on the host operating-system timezone.
    """
    try:
        settings = read_database_settings()
    except DatabaseConfigurationError as error:
        print(f"ERROR de configuración DB: {error}")
        return None

    try:
        connection = mysql.connector.connect(
            host=settings.host,
            port=settings.port,
            user=settings.user,
            password=settings.password,
            database=settings.database,
            use_pure=(os.name == "nt"),
            connection_timeout=5,
        )
    except mysql.connector.Error as error:
        print(
            "ERROR al conectar a HydroBox Core: "
            f"{error}"
        )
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
