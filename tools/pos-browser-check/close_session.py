# Runs in `odoo shell`: close the POS session, then check the posted entry
# and the two worksheets against the receipts. Expected values match
# run_orders.mjs.
s = env['pos.session'].search([('state', '!=', 'closed')], limit=1)
s.order_ids.filtered(lambda o: o.state == 'draft').unlink()
paid = s.order_ids.filtered(lambda o: o.state in ('paid', 'done'))
receipts = round(sum(paid.mapped('amount_tax')), 2)
if hasattr(s, 'post_closing_cash_details'):  # Odoo 19
    s.post_closing_cash_details(s.cash_register_balance_end)
    s.close_session_from_ui()
else:  # Odoo 20: counted cash goes in with the close, per payment method
    cash = s.get_closing_control_data()['default_cash_details']
    s.close_session_from_ui({cash['id']: cash['amount']})
# Odoo 19 posts one entry per session; 20 posts sales and refunds apart.
moves = s.move_ids if 'move_ids' in s._fields else s.move_id
tl = moves.line_ids.filtered('tax_line_id')
posted = lambda lines: round(-sum(lines.mapped('balance')), 2)
cat = lambda c: tl.filtered(lambda l: l.tax_line_id.durable_ma_tax_category == c)
day = moves[:1].date
st9 = env['durable.ma.st9.worksheet'].create({'date_from': day, 'date_to': day})
meals = env['durable.ma.meals.worksheet'].create({'date_from': day, 'date_to': day})
boston = meals.line_ids.filtered(lambda l: l.municipality_id.dor_code == '035')
got = {
    'receipts': receipts,
    'posted': posted(tl),
    'clothing': posted(cat('sales_clothing')),
    'sales': posted(cat('sales')),
    'meals_state': posted(cat('meals_state')),
    'meals_local': posted(cat('meals_local')),
    'st9_line1': st9.line1,
    'st9_line6': st9.line6,
    'st9_line7': st9.line7,
    'st9_collected': st9.tax_collected,
    'meals_boston_taxable': boston.taxable,
    'meals_boston_total': boston.total,
}
# Receipts: 1.56 + 0 + 4.69 + 0.01 + 0.31 + 0.71 + 2.19 = 9.47.
# Clothing: 1.56 + 0 + 4.69 + 0.01 + 0.31 + 1.56 = 8.13; sales 0.63; meals 0.63 + 0.08.
# ST-9: gross = 201.56-1.56 ... = 200+200+600+175.08+180+10+200 = 1565.08;
# taxable = 10 + clothing over $175 (worked back from the tax: 8.13 / 0.0625 = 130.08).
want = {
    'receipts': 9.47, 'posted': 9.47, 'clothing': 8.13, 'sales': 0.63,
    'meals_state': 0.63, 'meals_local': 0.08,
    'st9_line1': 1565.08, 'st9_line6': 140.08, 'st9_line7': 8.76, 'st9_collected': 8.76,
    'meals_boston_taxable': 10.01, 'meals_boston_total': 0.71,
}
env.cr.commit()
print('SESSION', 'PASS' if got == want else 'FAIL', got, 'expected', want)
