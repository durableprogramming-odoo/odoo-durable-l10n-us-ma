from odoo import models
from odoo.addons.account.models.chart_template import template

MODULE = "durable_l10n_us_ma"


class AccountChartTemplate(models.AbstractModel):
    _inherit = "account.chart.template"

    @template("us", "account.account")
    def _get_durable_ma_account_account(self):
        return self._parse_csv("us", "account.account", module=MODULE)

    @template("us", "account.tax.group")
    def _get_durable_ma_account_tax_group(self):
        return self._parse_csv("us", "account.tax.group", module=MODULE)

    @template("us", "account.tax")
    def _get_durable_ma_account_tax(self):
        taxes = self._parse_csv("us", "account.tax", module=MODULE)
        self._deref_account_tags("us", taxes)
        return taxes

    def _durable_ma_load_data(self, company):
        """Load this module's chart data into a company that already has the
        US chart. Same approach as l10n_ar_withholding's post-init hook."""
        chart = self.with_company(company)
        data = {
            model: chart._parse_csv("us", model, module=MODULE)
            for model in ("account.account", "account.tax.group", "account.tax")
        }
        chart._deref_account_tags("us", data["account.tax"])
        chart._pre_reload_data(company, {}, data)
        chart._load_data(data)
