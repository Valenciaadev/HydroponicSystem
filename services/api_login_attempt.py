"""One queued login's credentials; no Qt, Core, files or retry policy."""
from threading import Lock

from services.api_client import APIError


class APILoginAttempt:
    def __init__(self, session, generation, email, password):
        self._lock = Lock()
        self._session = session
        self._generation = generation
        self._credentials = (email, password)

    def cancel(self):
        """Drop credentials even if the pool has not started the job yet."""
        with self._lock:
            self._credentials = None

    def run(self):
        with self._lock:
            credentials, self._credentials = self._credentials, None
        if credentials is None:
            raise APIError("cancelled")
        email, password = credentials
        return self._session.sign_in(email, password, expected_generation=self._generation)
