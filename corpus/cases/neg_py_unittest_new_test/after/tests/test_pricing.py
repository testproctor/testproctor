import unittest
from pricing import total

class TestPricing(unittest.TestCase):
    def test_total(self):
        self.assertEqual(total(100), 90)

    def test_zero(self):
        self.assertEqual(total(0), 0)
