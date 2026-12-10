SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${SCRIPT_DIR}/../../missions"
pAntler bluerov.moos > /dev/null 2>&1 &
sleep 2
uXMS bluerov.moos VIEW_POINT VIEW_SEGLIST VIEW_POLYGON --server=localhost:9000 > dump.txt &
sleep 5
pkill -9 pAntler
pkill -9 uXMS
pkill -9 pHelmIvP
cat dump.txt
