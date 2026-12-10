#!/usr/bin/env bash
# =======================================================
# Run the headless MOOS-IvP mission (MOOSDB, pHelmIvP, pNodeReporter)
# =======================================================
set -e

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MOOS_HOME="${MOOS_HOME:-$HOME/moos-ivp}"
export PATH="$MOOS_HOME/bin:$PATH"

cd "${WS_DIR}/missions"
echo "=========================================================="
echo "Launching the headless MOOS-IvP Helm..."
echo "=========================================================="
pAntler bluerov.moos
