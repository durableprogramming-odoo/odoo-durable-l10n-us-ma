from odoo import Command

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


class MaTaxCommon(AccountTestInvoicingCommon):

    @classmethod
    @AccountTestInvoicingCommon.setup_country("us")
    def setUpClass(cls):
        super().setUpClass()
        ref = cls.env["account.chart.template"].ref
        cls.sales = ref("durable_ma_sales")
        cls.clothing = ref("durable_ma_sales_clothing")
        cls.sales_exempt = ref("durable_ma_sales_exempt")
        cls.exempt_materials = ref("durable_ma_sales_exempt_materials")
        cls.exempt_machinery = ref("durable_ma_sales_exempt_machinery")
        cls.use = ref("durable_ma_use")
        cls.meals = ref("durable_ma_meals")
        cls.meals_exempt = ref("durable_ma_meals_exempt")
        cls.rooms = ref("durable_ma_rooms")
        cls.rooms_str = ref("durable_ma_rooms_str")
        Town = cls.env["durable.ma.municipality"]
        cls.boston = Town.search([("dor_code", "=", "035")])
        cls.alford = Town.search([("dor_code", "=", "006")])
        cls.barnstable = Town.search([("dor_code", "=", "020")])
        cls.mattapoisett = Town.search([("dor_code", "=", "173")])

    @classmethod
    def _location(cls, town, date="2026-12-15"):
        wizard = cls.env["durable.ma.location.wizard"].create({
            "municipality_id": town.id, "date": date,
        })
        return wizard._apply()

    def _invoice(self, lines, move_type="out_invoice", post=True, date="2026-11-10",
                 fiscal_position=None):
        """lines: (price, taxes) or (price, taxes, quantity, discount)."""
        vals = []
        for line in lines:
            price, taxes = line[:2]
            quantity = line[2] if len(line) > 2 else 1
            discount = line[3] if len(line) > 3 else 0
            vals.append(Command.create({
                "name": "item", "price_unit": price, "quantity": quantity,
                "discount": discount, "tax_ids": [Command.set(taxes.ids)],
            }))
        move = self.env["account.move"].create({
            "move_type": move_type,
            "partner_id": self.partner_a.id,
            "invoice_date": date,
            "date": date,
            "invoice_line_ids": vals,
        })
        if fiscal_position:
            # Map the lines' taxes the way a POS or a salesperson picking the
            # fiscal position would.
            move.fiscal_position_id = fiscal_position
            for line in move.invoice_line_ids:
                line.tax_ids = fiscal_position.map_tax(line.tax_ids)
        if post:
            move.action_post()
        return move
