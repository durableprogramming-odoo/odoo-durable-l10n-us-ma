import datetime
from decimal import Decimal

from odoo.tests import BaseCase, tagged

from ..lib.clothing import clothing_tax, clothing_taxable
from ..lib.local_options import rate_on


@tagged("post_install", "-at_install")
class TestClothingLib(BaseCase):
    """M.G.L. c.64H s.6(k): tax only the part of each article above $175."""

    def test_threshold(self):
        cases = {
            "0.00": "0.00",
            "174.99": "0.00",
            "175.00": "0.00",
            "175.01": "0.00",   # 0.01 * 6.25% = 0.000625
            "175.07": "0.00",   # 0.004375
            "175.08": "0.01",   # 0.005 rounds half up
            "200.00": "1.56",   # DOR's example: $25 taxable, $1.56
            "1175.00": "62.50",
        }
        for price, tax in cases.items():
            with self.subTest(price=price):
                self.assertEqual(clothing_tax(price), Decimal(tax))

    def test_per_article_not_per_bill(self):
        # Two $100 shirts: nothing. Three $200 suits: 3 x $25.
        self.assertEqual(clothing_tax("100", 2), Decimal("0.00"))
        self.assertEqual(clothing_taxable("200", 3), Decimal("75"))
        self.assertEqual(clothing_tax("200", 3), Decimal("4.69"))  # 4.6875

    def test_discount_measured_after_discount(self):
        # 10% off $200 is $180: $5 taxable.
        self.assertEqual(clothing_taxable("200", 1, 10), Decimal("5"))
        self.assertEqual(clothing_tax("200", 1, 10), Decimal("0.31"))
        # 12.5% off $200 is exactly $175: nothing.
        self.assertEqual(clothing_tax("200", 1, "12.5"), Decimal("0.00"))
        # Just under that: $175.01 after discount.
        self.assertEqual(clothing_taxable("200.02", 1, "12.5"), Decimal("0.0175"))

    def test_refund(self):
        self.assertEqual(clothing_tax("200", -1), Decimal("-1.56"))
        self.assertEqual(clothing_tax("175", -2), Decimal("0.00"))


@tagged("post_install", "-at_install")
class TestRateOn(BaseCase):

    def test_effective_date_boundary(self):
        self.assertEqual(rate_on("2026-06-30", 0.75, "2026-07-01"), 0.0)
        self.assertEqual(rate_on("2026-07-01", 0.75, "2026-07-01"), 0.75)
        self.assertEqual(rate_on(datetime.date(2030, 1, 1), 0.75, datetime.date(2026, 7, 1)), 0.75)

    def test_pending_replaces_current(self):
        args = (4.0, "2020-10-01", 6.0, "2027-01-01")
        self.assertEqual(rate_on("2026-12-31", *args), 4.0)
        self.assertEqual(rate_on("2027-01-01", *args), 6.0)

    def test_pending_only(self):
        # Warwick: no rooms tax yet, 6% from 2027-01-01.
        self.assertEqual(rate_on("2026-12-31", 0, None, 6.0, "2027-01-01"), 0.0)
        self.assertEqual(rate_on("2027-01-01", 0, None, 6.0, "2027-01-01"), 6.0)

    def test_not_adopted(self):
        self.assertEqual(rate_on("2026-12-15"), 0.0)
        self.assertEqual(rate_on("2026-12-15", 0.75, None), 0.0)
