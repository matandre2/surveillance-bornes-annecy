import unittest
from monitor import is_available_transition


class AvailabilityTransitionTests(unittest.TestCase):
    def test_occupied_to_free_triggers(self):
        self.assertTrue(is_available_transition("occupe", "libre"))

    def test_free_to_free_does_not_trigger(self):
        self.assertFalse(is_available_transition("libre", "libre"))

    def test_unknown_to_free_does_not_trigger(self):
        self.assertFalse(is_available_transition("inconnu", "libre"))

    def test_occupied_to_occupied_does_not_trigger(self):
        self.assertFalse(is_available_transition("occupe", "occupe"))

    def test_occupied_to_unknown_does_not_trigger(self):
        self.assertFalse(is_available_transition("occupe", "inconnu"))


if __name__ == "__main__":
    unittest.main()
