"""Fresh catalog metadata READ for the active control page, without Qt."""
from dataclasses import dataclass

from services.control_executor import SAFE_OFF_KEYS


@dataclass(frozen=True)
class ActuatorCatalogItem:
    actuator_id: int
    actuator_key: str
    name: str
    actuator_type: str


def read_control_catalog(repository_factory):
    repository = repository_factory()
    rows = repository.list_actuators(active_only=True)
    result = []
    for row in rows:
        key = row["actuator_key"]
        if key not in SAFE_OFF_KEYS:
            continue
        item = ActuatorCatalogItem(int(row["actuator_id"]), key, str(row["name"]), str(row["actuator_type"]))
        result.append(item)
    return tuple(result)
