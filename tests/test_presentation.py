import unittest
from decimal import Decimal
from core.presentation import quantity, quantity_text

class PresentationTests(unittest.TestCase):
    def test_widget_float_noise(self):
        self.assertEqual(quantity(0.9999999999999999),Decimal("1.000"))
        self.assertEqual(quantity_text(quantity(0.9999999999999999)), "1")
    def test_three_decimal_precision(self):
        self.assertEqual(quantity("0.1234"),Decimal("0.123"))
        self.assertEqual(quantity_text("0.125"),"0,125")
        self.assertEqual(quantity_text("0.125",True),"0.125")
    def test_fx_four_decimal_places(self):
        self.assertEqual(quantity_text("55.3792",False,4),"55,3792")
    def test_zero(self):
        self.assertEqual(quantity_text(0),"0")
