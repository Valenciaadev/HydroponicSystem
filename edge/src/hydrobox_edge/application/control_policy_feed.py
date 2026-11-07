"""Download both control catalogs in the existing feed task, independently."""
from ..domain.errors import RateLimitedError, RemoteProtocolViolation, TransientAdapterError


class ControlPolicyFeedCoordinator:
    def __init__(self, *, smart_rules, automations):
        self._smart_rules = smart_rules
        self._automations = automations

    async def pull_once(self, *, now=None):
        failure = None
        for coordinator, options in ((self._smart_rules, {'now': now}), (self._automations, {})):
            try:
                # Calendar receipt time belongs AFTER the complete download.
                await coordinator.pull_once(**options)
            except TransientAdapterError as error:
                if (failure is None or isinstance(error, RemoteProtocolViolation) and not isinstance(failure, RateLimitedError)
                        or isinstance(error, RateLimitedError)
                        and (not isinstance(failure, RateLimitedError)
                             or (error.retry_after_seconds or 0) > (failure.retry_after_seconds or 0))):
                    failure = error
        if failure is not None:
            raise failure
