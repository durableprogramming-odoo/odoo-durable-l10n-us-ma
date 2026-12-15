# Runs in `odoo shell`: a Boston selling location and a POS that uses it.
ref = env['account.chart.template'].ref
assert 'pos_account_tax_python' in env.registry._init_modules, 'pos_account_tax_python is not installed'
boston = env['durable.ma.municipality'].search([('dor_code', '=', '035')])
fp = env['durable.ma.location.wizard'].create({'municipality_id': boston.id, 'date': '2026-12-15'})._apply()
cfg = env['pos.config'].create({'name': 'Boston Shop', 'tax_regime_selection': True,
                                'fiscal_position_ids': [(6, 0, fp.ids)],
                                'default_fiscal_position_id': fp.id})
if not cfg.payment_method_ids:
    cash_journal = env['account.journal'].search([('type', '=', 'cash'), ('company_id', '=', env.company.id)], limit=1)
    pm = env['pos.payment.method'].create({'name': 'Cash', 'journal_id': cash_journal.id, 'is_cash_count': True})
    cfg.payment_method_ids = [(6, 0, pm.ids)]
clothing, sales, meals = ref('durable_ma_sales_clothing'), ref('durable_ma_sales'), ref('durable_ma_meals')
for name, price, tax in [('Suit', 200.00, clothing), ('Shirt', 100.00, clothing), ('Coat', 175.08, clothing),
                         ('Gadget', 10.00, sales), ('Burger', 10.01, meals)]:
    env['product.template'].create({'name': name, 'list_price': price, 'available_in_pos': True,
                                    'taxes_id': [(6, 0, tax.ids)], 'type': 'consu'})
env.cr.commit()
print('CONFIG_ID', cfg.id)
