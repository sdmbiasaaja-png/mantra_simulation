#!/usr/bin/env python3
"""
MANTRA ROV — Backward-Compatible Desktop HMI Shim (`pid_tuner.py`).
-------------------------------------------------------------------
Canonical implementation lives in `dashboard_control.py` and the modular `hmi/` package.
This thin wrapper preserves imports (`PidTunerGui`, `DashboardControlGui`, `RovControlSystemGui`,
`Ros2Listener`, `safe_float`, `main`) and direct CLI execution (`./pid_tuner.py [--mode sim|real]`)
with zero subprocess shell invocation.
"""

from dashboard_control import (
    DashboardControlGui,
    OffshoreControlWindow,
    PidTunerGui,
    Ros2Listener,
    RovControlSystemGui,
    main,
    parse_cli_args,
    safe_float,
)

__all__ = [
    "OffshoreControlWindow",
    "DashboardControlGui",
    "RovControlSystemGui",
    "PidTunerGui",
    "Ros2Listener",
    "safe_float",
    "parse_cli_args",
    "main",
]

if __name__ == "__main__":
    main()
