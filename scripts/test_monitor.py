import unittest
from monitor import extract_points, is_available_transition, normalize_available


class AvailabilityMappingTests(unittest.TestCase):
    def test_api_value_one_means_available(self):
        self.assertEqual(normalize_available(1), "libre")
        self.assertEqual(normalize_available("1"), "libre")

    def test_api_value_two_means_occupied(self):
        self.assertEqual(normalize_available(2), "occupe")
        self.assertEqual(normalize_available("2"), "occupe")

    def test_unknown_api_value_stays_unknown(self):
        self.assertEqual(normalize_available(None), "inconnu")
        self.assertEqual(normalize_available(0), "inconnu")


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


class PlugSharePayloadTests(unittest.TestCase):
    def test_extracts_the_four_type2_points(self):
        ids = [
            "FRALLEGO999071-1",
            "FRALLEGO999071-2",
            "FRALLEGO999073-1",
            "FRALLEGO999073-2",
        ]
        payload = {
            "id": 717076,
            "stations": [
                {"network_station_id": point_id, "available": 2 if point_id.endswith(("-1", "073-2")) else 1}
                for point_id in ids
            ],
        }
        points = extract_points(payload)
        self.assertEqual(set(points), set(ids))
        self.assertEqual(points["FRALLEGO999071-2"]["occupation"], "libre")

    def test_missing_point_fails_closed(self):
        with self.assertRaises(RuntimeError):
            extract_points({"id": 717076, "stations": []})

    def test_wrong_location_fails_closed(self):
        with self.assertRaises(RuntimeError):
            extract_points({"id": 123, "stations": []})


if __name__ == "__main__":
    unittest.main()
