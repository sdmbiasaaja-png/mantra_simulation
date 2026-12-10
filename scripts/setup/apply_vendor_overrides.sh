#!/usr/bin/env bash
# ============================================================================
# ROV MANTRA — Apply Local Compatibility Overrides to Vendor Packages
# ============================================================================
# Applies the 4 ROS 2 Humble / Gazebo Harmonic compatibility patches onto the
# pinned vendor repositories imported via `vcs import src < mantra_deps.repos`:
#   1. ardupilot_gazebo/src/ArduPilotPlugin.cc
#   2. orb_slam_2_ros/CMakeLists.txt
#   3. mavros/mavros/src/lib/uas_stringify.cpp
#   4. mavros/libmavconn/include/mavconn/mavlink_dialect.hpp (disables missing ualberta.hpp)
# Also marks src/mavlink with COLCON_IGNORE so colcon uses ros-humble-mavlink.
# ============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
OVERRIDE_DIR="${SCRIPT_DIR}/vendor_overrides"

apply_override() {
    local rel_path="$1"
    local src_file="${OVERRIDE_DIR}/${rel_path}"
    local dst_file="${WS_DIR}/src/${rel_path}"

    if [ ! -f "${src_file}" ]; then
        echo "[ERROR] Missing override template: ${src_file}" >&2
        exit 1
    fi
    if [ ! -d "$(dirname "${dst_file}")" ]; then
        echo "[WARN] Target vendor directory missing for ${rel_path}. Run 'vcs import src < mantra_deps.repos' first." >&2
        exit 1
    fi
    cp -f "${src_file}" "${dst_file}"
    echo "[OK] Applied override -> src/${rel_path}"
}

echo "=== Applying ROV MANTRA Vendor Compatibility Overrides ==="
apply_override "ardupilot_gazebo/src/ArduPilotPlugin.cc"
apply_override "orb_slam_2_ros/CMakeLists.txt"
apply_override "mavros/mavros/src/lib/uas_stringify.cpp"
apply_override "mavros/libmavconn/include/mavconn/mavlink_dialect.hpp"

if [ -d "${WS_DIR}/src/mavlink" ]; then
    touch "${WS_DIR}/src/mavlink/COLCON_IGNORE"
    echo "[OK] Ensured src/mavlink/COLCON_IGNORE (using apt ros-humble-mavlink)"
fi

echo "=== All vendor overrides applied successfully ==="
