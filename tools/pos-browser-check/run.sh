#!/usr/bin/env bash
# End-to-end check of the MA taxes in Point of Sale, in a real browser.
#
# 1. Starts Odoo (docker, ../../../distributions) as a separate instance
#    (default name "ma") on its own ports, with this product mounted.
# 2. Creates a fresh database: US company in MA, POS and durable_l10n_us_ma
#    (account_tax_python and pos_account_tax_python come with it). Sets up a
#    Boston selling location and a POS that uses its fiscal position.
# 3. Drives the POS from a browser on the host (Playwright), rings up orders
#    and checks each receipt's tax: the $175 clothing formula, quantity,
#    a line discount, and Boston meals (6.25% + 0.75%).
# 4. Closes the session and checks the posted entry and both worksheets.
# 5. Opens the meals worksheet and the location wizard in the back office.
#
# Needs: docker, node, and a Chromium on the host (CHROME=/path, default:
# `chromium` on PATH).
#
# Usage: tools/pos-browser-check/run.sh [-n NAME] [VERSION]
#   VERSION  Odoo version, default 19.
#   -n NAME  docker instance name, default "ma" (or $INSTANCE).
# Ports come from ODOO_HTTP_PORT, MAILPIT_HTTP_PORT and DEBUGPY_PORT,
# default 8029, 8129 and 5629. For example, for Odoo 20 next to a 19 run:
#   ODOO_HTTP_PORT=8022 MAILPIT_HTTP_PORT=8122 DEBUGPY_PORT=5622 \
#     tools/pos-browser-check/run.sh -n ma20 20
set -euo pipefail
NAME="${INSTANCE:-ma}"
while getopts "n:" opt; do
  case "$opt" in
    n) NAME="$OPTARG" ;;
    *) echo "usage: $0 [-n NAME] [VERSION]" >&2; exit 2 ;;
  esac
done
shift $((OPTIND - 1))
V="${1:-19}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PRODUCT="$(cd "$HERE/../.." && pwd)"
DIST="$(cd "$PRODUCT/../../distributions" && pwd)"
DB=mapos_check
export SHARED_ADDONS="$PRODUCT"
export CHROME="${CHROME:-$(readlink -f "$(command -v chromium)")}"
# Own instance and ports, so it can run next to another stack of the same
# version.
export ODOO_HTTP_PORT="${ODOO_HTTP_PORT:-8029}" MAILPIT_HTTP_PORT="${MAILPIT_HTTP_PORT:-8129}" DEBUGPY_PORT="${DEBUGPY_PORT:-5629}"
ODOO=(./odoo -n "$NAME")
export PORT="$ODOO_HTTP_PORT" DB

cd "$DIST"
"${ODOO[@]}" up "$V" >/dev/null
"${ODOO[@]}" psql "$V" -d postgres -c "DROP DATABASE IF EXISTS $DB WITH (FORCE);" >/dev/null
"${ODOO[@]}" init "$V" -d "$DB" >/dev/null 2>&1
echo "c = env.company; c.country_id = env.ref('base.us'); c.state_id = env['res.country.state'].search([('code', '=', 'MA'), ('country_id.code', '=', 'US')]); env.cr.commit()" \
  | "${ODOO[@]}" shell "$V" -d "$DB" >/dev/null 2>&1
"${ODOO[@]}" install "$V" point_of_sale,durable_l10n_us_ma -d "$DB" >/dev/null 2>&1
CONFIG_ID="$("${ODOO[@]}" shell "$V" -d "$DB" < "$HERE/setup_pos.py" 2>/dev/null | sed -n 's/^CONFIG_ID //p')"
export CONFIG_ID

cd "$HERE"
[[ -d node_modules/playwright ]] || npm install --silent >/dev/null
node run_orders.mjs

cd "$DIST"
"${ODOO[@]}" shell "$V" -d "$DB" < "$HERE/close_session.py" 2>/dev/null | grep '^SESSION' | tee /dev/stderr | grep -q PASS

cd "$HERE"
node ui_check.mjs
