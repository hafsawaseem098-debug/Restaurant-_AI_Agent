import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent  # noqa: E402


class RestaurantTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        agent.RECORDS_DIR = Path(self.tmp.name)
        agent.OPEN, agent.CLOSE = 0, 24
        self.shop = agent.Restaurant()

    def tearDown(self):
        self.tmp.cleanup()

    def test_delivery_order(self):
        self.shop.add_to_order("biryani", 2)
        self.shop.add_to_order("lassi", 1)
        result = self.shop.place_order("Test", "000", "delivery", "Street 1")
        self.assertEqual(result["receipt"]["grand_total"], 1534)
        self.assertEqual(len(agent.read_rows("successful_orders.csv")), 1)
        self.assertEqual(self.shop.cart, {})

    def test_unclear_dish(self):
        self.assertFalse(self.shop.add_to_order("karahi", 1)["ok"])

    def test_empty_order(self):
        self.assertFalse(self.shop.place_order("Test", "000", "takeaway", "")["ok"])

    def test_tables_run_out(self):
        self.assertTrue(self.shop.reserve_table("A", "1", "2099-01-01", "20:00", 40)["ok"])
        self.assertFalse(self.shop.reserve_table("B", "2", "2099-01-01", "21:00", 2)["ok"])

    def test_past_reservation(self):
        self.assertFalse(self.shop.reserve_table("A", "1", "2000-01-01", "20:00", 2)["ok"])

    def test_complaint(self):
        self.assertTrue(self.shop.file_complaint("A", "1", "Cold food", "")["ok"])
        self.assertEqual(len(agent.read_rows("complaints.csv")), 1)


if __name__ == "__main__":
    unittest.main()
