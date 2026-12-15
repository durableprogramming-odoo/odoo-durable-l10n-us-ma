"""Massachusetts sales tax on clothing, per M.G.L. c.64H, s.6(k).

Pure Python with no Odoo imports, so it can be tested on its own.

Clothing is exempt "up to one hundred and seventy-five dollars of the sales
price on any article of clothing". Tax is due only on the part of each
article's price above $175: a $200 suit is taxed on $25, which is $1.56.
The rule is per article, never per bill: two $100 shirts owe nothing.
Athletic and protective clothing is fully taxable and should carry the
ordinary 6.25% tax instead.

Sources:
- https://malegislature.gov/Laws/GeneralLaws/PartI/TitleIX/Chapter64H/Section6
- https://www.mass.gov/guides/sales-and-use-tax ("Clothing", the $200 suit)

In Odoo this is the formula tax "MA Sales 6.25% (clothing over $175)":

    max(price_unit - 175, 0) * quantity * 0.0625

account_tax_python passes the unit price *after* the line's discount as
``price_unit``, so a store discount lowers the price the $175 is measured
against. That matches c.64H s.1, which leaves "cash discounts allowed and
taken" out of the sales price. DOR has no worked example of a discounted
article that we found, so treat that part as our reading of the statute.
"""

from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
RATE = Decimal("6.25")
THRESHOLD = Decimal("175")

# The same rule as an account_tax_python formula. Only min/max, arithmetic,
# comparisons, price_unit, quantity, base, product and uom are allowed there.
FORMULA = "max(price_unit - 175, 0) * quantity * 0.0625"


def clothing_taxable(price_unit, quantity=1, discount=0):
    """Taxable amount of a line of identical articles: the part of each
    article's (discounted) price above $175, times the quantity.

    ``discount`` is a percentage, as on an Odoo line. A negative quantity
    (a refund in POS) gives a negative amount.
    """
    price = Decimal(str(price_unit)) * (1 - Decimal(str(discount)) / 100)
    return max(price - THRESHOLD, Decimal(0)) * Decimal(str(quantity))


def clothing_tax(price_unit, quantity=1, discount=0, rate=RATE):
    """Tax on a line of identical articles, rounded half up to the cent."""
    taxable = clothing_taxable(price_unit, quantity, discount)
    return (taxable * Decimal(str(rate)) / 100).quantize(CENT, rounding=ROUND_HALF_UP)
