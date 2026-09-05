from models.db_connection import connect_v2_db


class RepositoryConnectionError(RuntimeError):
    """A repository could not open its HydroBox Core connection."""


class RepositoryBase:
    """Shared, injectable connection boundary for Core repositories."""

    def __init__(self, connection_factory=None):
        self._connection_factory = connection_factory or connect_v2_db

    def _connect(self):
        connection = self._connection_factory()
        if connection is None:
            raise RepositoryConnectionError(
                "No fue posible conectar a HydroBox DB v2."
            )
        return connection
