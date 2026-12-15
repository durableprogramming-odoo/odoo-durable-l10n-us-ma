"""Switch the MA earned sick time accrual to hours from Attendances.

hr_holidays alone accrues "hourly" plans on the hours of the employee's
working schedule. hr_holidays_attendance adds a "Per Hour Worked" frequency
that counts checked-in hours instead. M.G.L. c.149, s.148C(d) accrues sick
time on hours worked, so when Attendances is installed this module moves
the shipped plan to that frequency.

Caveat: hr_holidays_attendance leaves out overtime that has not been
approved. The regulation counts overtime hours (940 CMR 33.03(4)), so
companies that use overtime approval need to approve it, or turn approval
off, for accrual to be complete.
"""

PLAN_LEVEL = "durable_l10n_us_ma_hr.accrual_level_earned_sick_time"


def _post_init_hook(env):
    level = env.ref(PLAN_LEVEL, raise_if_not_found=False)
    if level and level.frequency == "hourly":
        level.frequency = "worked_hours"


def _uninstall_hook(env):
    # hr_holidays_attendance deletes levels using its frequency when it is
    # uninstalled; put ours back first.
    level = env.ref(PLAN_LEVEL, raise_if_not_found=False)
    if level and level.frequency == "worked_hours":
        level.frequency = "hourly"
