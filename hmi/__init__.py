"""
MANTRA ROV — Industrial Offshore HMI Package (ISA-101 Compliant)
----------------------------------------------------------------
Modular PyQt5 Ground Control Console supporting:
- Launch isolation (`--mode sim` vs `--mode real`)
- Permanent Global E-STOP / KILL + Safe RESET E-STOP Latch Release
- Contextual Validated Control Law Selector (Cascaded PID vs 18-State LQR-I + Fossen FF)
- Subsea Health Strip (Leak, Battery, Temperature, Heartbeat/Stale >500ms, EKF3 Observability)
- Continuous Unwrapped Tether Turns Counter & Auto Black-Box Session CSV Logger
- Dual Theme (Dark Bridge & High-Contrast Sunlight) + Pilot View & Engineer View
"""

from .tokens import DARK_TOKENS, LIGHT_TOKENS, get_tokens, build_console_qss
from .tether import TetherTurnsTracker
from .blackbox import BlackBoxRecorder
from .safety import StaleWatchdog, ControlLawMapper

__all__ = [
    "DARK_TOKENS",
    "LIGHT_TOKENS",
    "get_tokens",
    "build_console_qss",
    "TetherTurnsTracker",
    "BlackBoxRecorder",
    "StaleWatchdog",
    "ControlLawMapper",
]
