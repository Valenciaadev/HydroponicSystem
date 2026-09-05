import unittest
from unittest.mock import Mock

from services.dosing_service import DosingService


class DosingServiceCompatibilityTests(unittest.TestCase):
    def test_manual_entry_point_delegates_to_general_request(self):
        service = DosingService(
            nutrient_repository=Mock(),
            actuator_repository=Mock(),
        )
        expected = {"accepted": True}
        service.request_dose = Mock(return_value=expected)

        result = service.request_manual_dose(
            "flora_grow_pump",
            "2.5",
            object(),
            requested_by_user_id=7,
        )

        self.assertIs(result, expected)
        service.request_dose.assert_called_once_with(
            "flora_grow_pump",
            "2.5",
            unittest.mock.ANY,
            requested_by_user_id=7,
        )


if __name__ == "__main__":
    unittest.main()
