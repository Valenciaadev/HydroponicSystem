import unittest
from unittest.mock import Mock

from models.repositories import (
    ActuatorRepository,
    AlertRepository,
    AutomationRepository,
    CropRepository,
    MeasurementRepository,
    NutrientRepository,
    RepositoryConnectionError,
    SensorRepository,
    SmartRuleRepository,
    UserRepository,
)


REPOSITORIES = (
    ActuatorRepository,
    AlertRepository,
    AutomationRepository,
    CropRepository,
    MeasurementRepository,
    NutrientRepository,
    SensorRepository,
    SmartRuleRepository,
    UserRepository,
)


class RepositoryBaseTests(unittest.TestCase):
    def test_all_repositories_use_injected_connection_factory(self):
        connection = object()

        for repository_type in REPOSITORIES:
            with self.subTest(repository=repository_type.__name__):
                factory = Mock(return_value=connection)
                repository = repository_type(connection_factory=factory)

                self.assertIs(repository._connect(), connection)
                factory.assert_called_once_with()

    def test_all_repositories_raise_same_error_when_unavailable(self):
        for repository_type in REPOSITORIES:
            with self.subTest(repository=repository_type.__name__):
                repository = repository_type(connection_factory=lambda: None)

                with self.assertRaises(RepositoryConnectionError):
                    repository._connect()

    def test_public_package_exports_are_complete(self):
        import models.repositories as repositories
        import services

        expected_repositories = {
            "ActuatorRepository",
            "AlertRepository",
            "AutomationRepository",
            "CropRepository",
            "MeasurementRepository",
            "NutrientRepository",
            "SensorRepository",
            "SmartRuleRepository",
            "UserRepository",
        }
        expected_services = {
            "ActuatorCommandService",
            "AlertService",
            "ApplicationInstanceLock",
            "AutomationEngine",
            "AutomationService",
            "DispatchError",
            "DosingService",
            "ScheduleCalculator",
            "SmartRuleService",
        }

        self.assertTrue(expected_repositories.issubset(repositories.__all__))
        self.assertTrue(expected_services.issubset(services.__all__))
        for name in expected_repositories:
            self.assertTrue(callable(getattr(repositories, name)))
        for name in expected_services:
            self.assertTrue(callable(getattr(services, name)))


if __name__ == "__main__":
    unittest.main()
