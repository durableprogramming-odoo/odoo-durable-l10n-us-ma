{
    "name": "MA Sick Time: Attendance",
    "summary": "Accrue Massachusetts earned sick time on hours actually worked "
    "(attendance) instead of scheduled hours",
    "version": "19.0.1.0.0",
    "category": "Human Resources/Time Off",
    "website": "https://durableprogramming.com",
    "author": "Durable Programming",
    "license": "LGPL-3",
    "images": ["static/description/banner.jpg"],
    "countries": ["us"],
    "depends": ["durable_l10n_us_ma_hr", "hr_holidays_attendance"],
    "post_init_hook": "_post_init_hook",
    "uninstall_hook": "_uninstall_hook",
    "auto_install": True,
    "installable": True,
}
