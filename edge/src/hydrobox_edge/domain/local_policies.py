"""Read-only window over installed policies; no planning or execution semantics."""
from uuid import UUID

PAGE_SIZE = 8
MAX_DEFINITION_BYTES = 3072
POLICY_SCOPE = 'policies.installed.read'
COLLECTIONS = frozenset({'automations', 'smart_rules'})


class PolicyRevisionChanged(ValueError):
    def __init__(self):
        super().__init__('installed policies changed')


def validate_page_request(collection, after, revision):
    if type(collection) is not str or collection not in COLLECTIONS:
        raise ValueError('invalid policy collection')
    if after is not None:
        try:
            parsed = UUID(after)
            if type(after) is not str or str(parsed) != after or parsed.version not in (1, 2, 3, 4, 5):
                raise ValueError
        except (ValueError, TypeError, AttributeError):
            raise ValueError('invalid policy cursor') from None
        if revision is None:
            raise ValueError('policy continuation requires revision')
    if revision is not None and (type(revision) is not str or len(revision) != 64
                                or any(c not in '0123456789abcdef' for c in revision)):
        raise ValueError('invalid policy revision')
