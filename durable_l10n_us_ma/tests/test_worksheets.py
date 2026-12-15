from odoo import fields
from odoo.tests import tagged

from .common import MaTaxCommon


@tagged("post_install", "-at_install")
class TestSt9Worksheet(MaTaxCommon):

    def _worksheet(self):
        return self.env["durable.ma.st9.worksheet"].create({
            "date_from": "2026-11-01", "date_to": "2026-11-30",
        })

    def test_st9_lines(self):
        self._invoice([(1000.00, self.sales)])
        # Clothing: $200 suit ($25 taxable), $100 shirt (nothing), 2 x $180
        # with 10% off ($162 each: nothing).
        self._invoice([(200.00, self.clothing), (100.00, self.clothing), (180.00, self.clothing, 2, 10)])
        self._invoice([(300.00, self.sales_exempt)])
        self._invoice([(50.00, self.exempt_materials)])
        self._invoice([(70.00, self.exempt_machinery)])
        self._invoice([(400.00, self.use)], move_type="in_invoice")
        self._invoice([(100.00, self.sales)], move_type="out_refund")
        self._invoice([(999.00, self.sales)], date="2026-12-01")  # next period
        self._invoice([(123.00, self.sales)], post=False)  # draft

        ws = self._worksheet()
        self.assertAlmostEqual(ws.clothing_sales, 624.00)
        self.assertAlmostEqual(ws.clothing_taxable, 25.00)
        # 1000 - 100 refund + 624 clothing + 300 + 50 + 70
        self.assertAlmostEqual(ws.line1, 1944.00)
        self.assertAlmostEqual(ws.line2, 300.00 + 599.00)
        self.assertAlmostEqual(ws.line3, 50.00)
        self.assertAlmostEqual(ws.line4, 70.00)
        self.assertAlmostEqual(ws.line5, 1019.00)
        self.assertAlmostEqual(ws.line6, 925.00)  # 900 + 25
        self.assertAlmostEqual(ws.line7, 57.81)  # 57.8125
        self.assertAlmostEqual(ws.line8, 400.00)
        self.assertAlmostEqual(ws.line9, 25.00)
        self.assertAlmostEqual(ws.line10, 82.81)
        ws.write({"line11": 1.00, "line13": 50.00, "line15": 2.00})
        self.assertAlmostEqual(ws.line12, 81.81)
        self.assertAlmostEqual(ws.line14, 31.81)
        self.assertAlmostEqual(ws.line16, 33.81)
        # Collected: 62.50 - 6.25 + 1.56 = 57.81
        self.assertAlmostEqual(ws.tax_collected, 57.81)
        self.assertAlmostEqual(ws.difference, 0.0)

    def test_st9_clothing_refund(self):
        self._invoice([(200.00, self.clothing)])
        self._invoice([(200.00, self.clothing)], move_type="out_refund")
        ws = self._worksheet()
        self.assertAlmostEqual(ws.clothing_taxable, 0.0)
        self.assertAlmostEqual(ws.line1, 0.0)
        self.assertAlmostEqual(ws.line7, 0.0)

    def test_default_period_is_last_month(self):
        for model in ("durable.ma.st9.worksheet", "durable.ma.meals.worksheet"):
            with self.subTest(model=model):
                ws = self.env[model].create({})
                self.assertEqual(ws.date_from.day, 1)
                self.assertEqual(ws.date_to.month, ws.date_from.month)
                self.assertLess(ws.date_to, fields.Date.today().replace(day=1))

    def test_st9_report_renders(self):
        self._invoice([(100.00, self.sales)])
        html, _ = self.env["ir.actions.report"]._render_qweb_html(
            "durable_l10n_us_ma.report_st9", self._worksheet().ids
        )
        self.assertIn(b"ST-9", html)


@tagged("post_install", "-at_install")
class TestMealsWorksheet(MaTaxCommon):

    def _worksheet(self):
        return self.env["durable.ma.meals.worksheet"].create({
            "date_from": "2026-11-01", "date_to": "2026-11-30",
        })

    def test_meals_by_location(self):
        boston = self._location(self.boston)
        alford = self._location(self.alford)
        self._invoice([(100.00, self.meals), (50.00, self.meals_exempt)], fiscal_position=boston)
        self._invoice([(200.00, self.meals)], fiscal_position=alford)
        self._invoice([(10.00, self.meals)])  # no location set

        ws = self._worksheet()
        rows = {line.municipality_id.name or "": line for line in ws.line_ids}
        self.assertEqual(set(rows), {"Boston", "Alford", ""})
        b = rows["Boston"]
        self.assertAlmostEqual(b.gross, 150.00)
        self.assertAlmostEqual(b.exempt, 50.00)
        self.assertAlmostEqual(b.taxable, 100.00)
        self.assertAlmostEqual(b.state_tax, 6.25)
        self.assertAlmostEqual(b.local_tax, 0.75)
        self.assertAlmostEqual(b.total, 7.00)
        self.assertAlmostEqual(b.collected, 7.00)
        a = rows["Alford"]
        self.assertAlmostEqual(a.taxable, 200.00)
        self.assertAlmostEqual(a.local_tax, 0.0)
        self.assertAlmostEqual(a.total, 12.50)
        self.assertAlmostEqual(rows[""].taxable, 10.00)
        self.assertTrue(ws.unassigned)
        self.assertAlmostEqual(ws.total_gross, 360.00)
        self.assertAlmostEqual(ws.total_due, 7.00 + 12.50 + 0.63)
        self.assertAlmostEqual(ws.difference, 0.0)

    def test_meals_report_renders(self):
        fp = self._location(self.boston)
        self._invoice([(100.00, self.meals)], fiscal_position=fp)
        html, _ = self.env["ir.actions.report"]._render_qweb_html(
            "durable_l10n_us_ma.report_meals", self._worksheet().ids
        )
        self.assertIn(b"Boston", html)
        self.assertIn(b"Unverified", html)
