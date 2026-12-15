from . import models
from . import wizard


def _post_init_hook(env):
    """Add the MA taxes to companies that already use the US chart.

    New companies get them from the @template methods when the chart is
    installed; this covers companies set up before the module was.
    """
    companies = env["res.company"].search(
        [("chart_template", "=", "us"), ("parent_id", "=", False)]
    )
    for company in companies:
        env["account.chart.template"]._durable_ma_load_data(company)
