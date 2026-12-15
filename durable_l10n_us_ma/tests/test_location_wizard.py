from odoo.tests import tagged

from .common import MaTaxCommon


def _rates(taxes):
    return sorted((t.durable_ma_tax_category, round(t.amount, 4)) for t in taxes)


@tagged("post_install", "-at_install")
class TestLocationWizard(MaTaxCommon):

    def test_municipality_table(self):
        Town = self.env["durable.ma.municipality"]
        self.assertEqual(Town.search_count([]), 351)
        self.assertEqual(self.boston.meals_rate, 0.75)
        self.assertEqual(self.boston.rooms_rate, 6.5)
        self.assertTrue(self.boston.convention_center_fee)
        self.assertEqual(self.barnstable.cape_fund_rate, 2.75)
        self.assertFalse(self.alford.meals_rate)
        self.assertEqual(Town.search_count([("convention_center_fee", "=", True)]), 6)
        self.assertEqual(Town.search_count([("cape_fund_rate", ">", 0)]), 15)

    def test_boston(self):
        fp = self._location(self.boston)
        self.assertEqual(fp.durable_ma_municipality_id, self.boston)
        self.assertFalse(fp.auto_apply)
        self.assertEqual(_rates(fp.map_tax(self.meals)), [("meals_local", 0.75), ("meals_state", 6.25)])
        self.assertEqual(_rates(fp.map_tax(self.rooms)), [
            ("rooms_convention", 2.75), ("rooms_local", 6.5), ("rooms_state", 5.7),
        ])
        self.assertEqual(_rates(fp.map_tax(self.rooms_str)), [
            ("rooms_convention", 2.75), ("rooms_impact", 3.0), ("rooms_local", 6.5), ("rooms_state", 5.7),
        ])
        # Sales tax isn't location based: it passes through.
        self.assertEqual(fp.map_tax(self.sales), self.sales)
        # The per-town taxes are tied to Boston.
        self.assertEqual(fp.map_tax(self.meals).durable_ma_municipality_id, self.boston)

    def test_boston_invoice_amounts(self):
        fp = self._location(self.boston)
        move = self._invoice([(100.0, self.meals)], fiscal_position=fp)
        self.assertAlmostEqual(move.amount_tax, 7.00)
        move = self._invoice([(100.0, self.rooms)], fiscal_position=fp)
        self.assertAlmostEqual(move.amount_tax, 14.95)  # 5.7 + 6.5 + 2.75

    def test_local_meals_on_its_own_line(self):
        # TIR 09-13: a combined line must read "state and local tax"; we show
        # the local excise on its own line instead, each tax rounded on its own.
        fp = self._location(self.boston)
        taxes = fp.map_tax(self.meals)
        state = taxes.filtered(lambda t: t.durable_ma_tax_category == "meals_state")
        local = taxes.filtered(lambda t: t.durable_ma_tax_category == "meals_local")
        self.assertEqual(local.tax_group_id.name, "MA Local Meals Tax")
        self.assertNotEqual(local.tax_group_id, state.tax_group_id)
        move = self._invoice([(27.25, self.meals)], fiscal_position=fp)
        groups = {g["group_name"]: g["tax_amount_currency"]
                  for sub in move.tax_totals["subtotals"] for g in sub["tax_groups"]}
        self.assertAlmostEqual(groups["MA Meals Tax"], 1.70)
        self.assertAlmostEqual(groups["MA Local Meals Tax"], 0.20)

    def test_local_meals_group_added_on_rerun(self):
        # A company whose chart predates the group still gets it.
        group = self.env["account.chart.template"].ref("durable_ma_tax_group_meals_local")
        local = self._location(self.boston).map_tax(self.meals).filtered(
            lambda t: t.durable_ma_tax_category == "meals_local")
        local.tax_group_id = self.env["account.chart.template"].ref("durable_ma_tax_group_meals")
        self.env["ir.model.data"].search([
            ("module", "=", "account"), ("model", "=", "account.tax.group"),
            ("res_id", "=", group.id)]).unlink()
        self._location(self.boston)
        self.assertEqual(local.tax_group_id.name, "MA Local Meals Tax")

    def test_town_without_local_meals(self):
        fp = self._location(self.alford)
        self.assertEqual(_rates(fp.map_tax(self.meals)), [("meals_state", 6.25)])
        self.assertEqual(_rates(fp.map_tax(self.rooms)), [("rooms_local", 6.0), ("rooms_state", 5.7)])

    def test_cape_cod_fund(self):
        fp = self._location(self.barnstable)
        self.assertIn(("rooms_cape", 2.75), _rates(fp.map_tax(self.rooms)))
        self.assertNotIn("rooms_convention", [c for c, _r in _rates(fp.map_tax(self.rooms))])

    def test_idempotent(self):
        Tax = self.env["account.tax"].with_context(active_test=False)
        fp = self._location(self.boston)
        before = Tax.search_count([("durable_ma_municipality_id", "=", self.boston.id)])
        fp2 = self._location(self.boston)
        self.assertEqual(fp, fp2)
        self.assertEqual(Tax.search_count([("durable_ma_municipality_id", "=", self.boston.id)]), before)

    def test_pending_rate_and_rerun(self):
        # Mattapoisett: no local rooms tax yet; 6% and a 3% impact fee from
        # 2027-01-01 (DLS data as of 2026-12-15).
        fp = self._location(self.mattapoisett, date="2026-12-31")
        self.assertEqual(_rates(fp.map_tax(self.rooms_str)), [("rooms_state", 5.7)])
        self._location(self.mattapoisett, date="2027-01-01")
        self.assertEqual(_rates(fp.map_tax(self.rooms_str)), [
            ("rooms_impact", 3.0), ("rooms_local", 6.0), ("rooms_state", 5.7),
        ])
        # Going back archives the taxes that no longer apply.
        self._location(self.mattapoisett, date="2026-12-31")
        self.assertEqual(_rates(fp.map_tax(self.rooms_str)), [("rooms_state", 5.7)])
        archived = self.env["account.tax"].with_context(active_test=False).search([
            ("durable_ma_municipality_id", "=", self.mattapoisett.id), ("active", "=", False),
        ])
        self.assertEqual(_rates(archived), [("rooms_impact", 3.0), ("rooms_local", 6.0)])
        # And forward again reuses them.
        self._location(self.mattapoisett, date="2027-01-01")
        self.assertFalse(archived.filtered(lambda t: not t.active))

    def test_preview(self):
        wizard = self.env["durable.ma.location.wizard"].create({
            "municipality_id": self.boston.id, "date": "2026-12-15",
        })
        self.assertIn("6.5%", wizard.preview)
        self.assertIn("convention center", wizard.preview)
