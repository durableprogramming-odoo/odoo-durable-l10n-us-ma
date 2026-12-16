from odoo import fields, models


class HrWorkEntryType(models.Model):
    _inherit = "hr.work.entry.type"

    durable_ma_waiting_days = fields.Integer(
        "Usable After (days)",
        help="Time off of this type can't start before this many calendar days "
        "after the employee's first contract date. Massachusetts earned sick "
        "time: 90 (940 CMR 33.03). 0 turns the check off.",
    )
    durable_ma_min_hours = fields.Float(
        "Minimum Request (hours)",
        help="Requests shorter than this are refused. Massachusetts earned sick "
        "time: 1 hour (940 CMR 33.03). 0 turns the check off.",
    )
