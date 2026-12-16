{
    "name": "MA Time Off",
    "summary": "Massachusetts earned sick time accrual plans, a PFML leave type "
    "and MA legal holidays",
    "version": "20.0.1.0.0",
    "category": "Human Resources/Time Off",
    "website": "https://durableprogramming.com",
    "author": "Durable Programming",
    "license": "LGPL-3",
    "images": ["static/description/banner.jpg"],
    "countries": ["us"],
    "depends": ["hr_holidays"],
    "data": [
        "security/ir.model.access.csv",
        "data/hr_leave_data.xml",
        "views/hr_leave_type_views.xml",
        "wizard/ma_holiday_wizard_views.xml",
    ],
    "installable": True,
}
