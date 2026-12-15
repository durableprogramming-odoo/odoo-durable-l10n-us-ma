from dateutil.relativedelta import relativedelta

from odoo import fields


def first_of_last_month(_records=None):
    """Field default: Odoo passes the records, so the argument is ignored."""
    return fields.Date.today().replace(day=1) - relativedelta(months=1)


def end_of_last_month(_records=None):
    return first_of_last_month() + relativedelta(months=1, days=-1)


class LedgerReader:
    """Reads posted journal items for a company and period.

    Sales amounts come back positive (credits), purchase amounts positive
    (debits). Taxes are searched with archived ones included, so a tax
    retired by the location wizard still counts for the periods it was used.
    """

    def __init__(self, env, company, date_from, date_to):
        self.env = env
        self.company = company
        self.domain = [
            ("company_id", "=", company.id),
            ("parent_state", "=", "posted"),
            ("date", ">=", date_from),
            ("date", "<=", date_to),
        ]

    def taxes(self, categories, **extra):
        domain = [
            ("company_id", "=", self.company.id),
            ("durable_ma_tax_category", "in", list(categories)),
        ]
        domain += [(k, "=", v) for k, v in extra.items()]
        return self.env["account.tax"].with_context(active_test=False).search(domain)

    def base(self, taxes, sign=-1):
        """Base amount of the journal items carrying ``taxes``."""
        if not taxes:
            return 0.0
        lines = self.env["account.move.line"].search(self.domain + [("tax_ids", "in", taxes.ids)])
        return sign * sum(lines.mapped("balance"))

    def tax(self, taxes, sign=-1):
        """Tax posted for ``taxes``."""
        if not taxes:
            return 0.0
        lines = self.env["account.move.line"].search(self.domain + [("tax_line_id", "in", taxes.ids)])
        return sign * sum(lines.mapped("balance"))
