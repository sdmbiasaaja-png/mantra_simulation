"""
Continuous Unwrapped Yaw Integrator for ROV Tether Turns Monitoring.
Prevents umbilical cable twisting during prolonged subsea operations.
"""

import math
from typing import Optional


class TetherTurnsTracker:
    """Integrates continuous unwrapped compass heading (0..360 deg) into signed tether turns."""

    def __init__(self, warn_turns: float = 2.0, crit_turns: float = 3.5):
        self.warn_turns = float(warn_turns)
        self.crit_turns = float(crit_turns)
        self._last_heading_deg: Optional[float] = None
        self._accumulated_deg: float = 0.0

    @property
    def turns(self) -> float:
        return self._accumulated_deg / 360.0

    @property
    def accumulated_deg(self) -> float:
        return self._accumulated_deg

    def update_heading_deg(self, heading_deg: float) -> float:
        """Ingest compass heading in degrees (0..360, +CW) and return signed turn count."""
        try:
            val = float(heading_deg)
        except (TypeError, ValueError):
            return self.turns
        if not math.isfinite(val):
            return self.turns

        norm = val % 360.0
        if self._last_heading_deg is None:
            self._last_heading_deg = norm
            return self.turns

        delta = ((norm - self._last_heading_deg + 180.0) % 360.0) - 180.0
        self._accumulated_deg += delta
        self._last_heading_deg = norm
        return self.turns

    def reset(self) -> None:
        """Zero accumulated turn count while keeping current heading reference."""
        self._accumulated_deg = 0.0

    def format_display(self) -> str:
        t = self.turns
        if abs(t) < 0.01:
            return "0.00 NEUTRAL"
        direction = "CW" if t > 0.0 else "CCW"
        return f"{t:+.2f} {direction}"

    def severity(self) -> str:
        abs_t = abs(self.turns)
        if abs_t >= self.crit_turns:
            return "critical"
        if abs_t >= self.warn_turns:
            return "warning"
        return "nominal"
