from odoo.tests import tagged

from .common import MaTaxCommon


@tagged("post_install", "-at_install")
class TestMaTaxes(MaTaxCommon):

    def test_chart_loaded(self):
        self.assertEqual(self.sales.amount, 6.25)
        self.assertEqual(self.sales.durable_ma_tax_category, "sales")
        self.assertEqual(self.clothing.amount_type, "code")
        self.assertEqual(self.meals.durable_ma_tax_category, "meals_state")
        self.assertEqual(self.rooms.amount, 5.7)
        tax_account = self.sales.invoice_repartition_line_ids.filtered(
            lambda r: r.repartition_type == "tax"
        ).account_id
        self.assertEqual(tax_account.code, "251210")

    def test_clothing_boundaries(self):
        cases = [
            ((175.00, self.clothing), 0.00),
            ((175.01, self.clothing), 0.00),
            ((175.08, self.clothing), 0.01),
            ((200.00, self.clothing), 1.56),
            ((200.00, self.clothing, 3), 4.69),    # 3 x $25 = 75 -> 4.6875
            ((200.00, self.clothing, 1, 10), 0.31),  # $180 after 10% off
            ((200.00, self.clothing, 1, 12.5), 0.00),  # exactly $175 after discount
        ]
        for line, tax in cases:
            with self.subTest(line=line):
                move = self._invoice([line])
                self.assertAlmostEqual(move.amount_tax, tax)

    def test_clothing_per_article(self):
        # Two $100 shirts on one bill: nothing, though the bill is $200.
        move = self._invoice([(100.00, self.clothing), (100.00, self.clothing)])
        self.assertAlmostEqual(move.amount_tax, 0.0)
        self.assertAlmostEqual(move.amount_total, 200.0)

    def test_clothing_refund(self):
        move = self._invoice([(200.00, self.clothing)], move_type="out_refund")
        self.assertAlmostEqual(move.amount_tax, 1.56)
        tax_line = move.line_ids.filtered("tax_line_id")
        self.assertAlmostEqual(tax_line.balance, 1.56)  # debit: tax given back

    def test_clothing_round_globally(self):
        # 2 lines of $200.08: 25.08 * 6.25% = 1.5675 each. Per line: 1.57 +
        # 1.57; globally: 3.135 -> 3.14 (Odoo rounds the document total).
        self.env.company.tax_calculation_rounding_method = "round_globally"
        move = self._invoice([(200.08, self.clothing), (200.08, self.clothing)])
        self.assertAlmostEqual(move.amount_tax, 3.14)

    def test_use_tax_self_assessed(self):
        bill = self._invoice([(400.00, self.use)], move_type="in_invoice")
        # The vendor's total is unchanged; 25.00 goes to the payable.
        self.assertAlmostEqual(bill.amount_total, 400.0)
        payable = bill.line_ids.filtered(lambda l: l.account_id.code == "251210")
        self.assertAlmostEqual(payable.balance, -25.0)

    def test_post_init_hook_idempotent(self):
        Tax = self.env["account.tax"]
        domain = [("company_id", "=", self.env.company.id), ("durable_ma_tax_category", "!=", False)]
        before = Tax.search_count(domain)
        self.env["account.chart.template"]._durable_ma_load_data(self.env.company)
        self.assertEqual(Tax.search_count(domain), before)
