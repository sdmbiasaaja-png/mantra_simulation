"""
Control Law Safety Layer:
1. Per-source Heartbeat & Stale Data Watchdog (> 500 ms threshold on telemetry/navigation streams).
2. Validated Control Law Mapper ensuring 100% compatibility with ros2_moos_bridge.py ('PID', 'LQRI', 'FF_LQRI').
3. Yaw wrap-around segment breaker (inserts NaN across 0 <-> 360 deg crossings so plots never draw vertical lines).
"""

import collections
import math
import time
from typing import Deque, Dict, List, Optional, Tuple


class StaleWatchdog:
    """Monitors message ages across fast telemetry (500 ms) and slow FCU status streams (2.5 s)."""

    THRESHOLDS: Dict[str, float] = {
        "telemetry": 0.50,     # 20 Hz stream -> STALE if > 500 ms
        "pose": 0.50,          # 20-50 Hz stream -> STALE if > 500 ms
        "rc_out": 0.50,        # Thruster PWM output -> STALE if > 500 ms
        "mavros_state": 2.50,  # ~1 Hz FCU heartbeat -> matches ControlArbiter 2.5 s watchdog
        "battery": 3.00,
        "temp": 3.00,
        "ekf": 3.00,
    }

    def __init__(self, telemetry_stale_sec: float = 0.50, critical_lost_sec: float = 2.00):
        self.telemetry_stale_sec = float(telemetry_stale_sec)
        self.critical_lost_sec = float(critical_lost_sec)
        self._last_rx: Dict[str, float] = {}
        self._telem_timestamps: Deque[float] = collections.deque(maxlen=30)

    def mark_received(self, source: str, ts: Optional[float] = None) -> None:
        now = time.monotonic() if ts is None else float(ts)
        self._last_rx[source] = now
        if source == "telemetry":
            self._telem_timestamps.append(now)

    def age(self, source: str, now: Optional[float] = None) -> Optional[float]:
        if source not in self._last_rx:
            return None
        ref = time.monotonic() if now is None else float(now)
        return max(0.0, ref - self._last_rx[source])

    def is_source_stale(self, source: str, now: Optional[float] = None) -> bool:
        a = self.age(source, now=now)
        if a is None:
            return False
        limit = self.telemetry_stale_sec if source == "telemetry" else self.THRESHOLDS.get(source, 1.0)
        return a > limit

    def telemetry_status(self, now: Optional[float] = None) -> str:
        """Returns 'STANDBY' (never received), 'LIVE' (<=500ms), 'STALE' (500ms..2.0s), or 'LOST' (>2.0s)."""
        a = self.age("telemetry", now=now)
        if a is None:
            return "STANDBY"
        if a <= self.telemetry_stale_sec:
            return "LIVE"
        if a <= self.critical_lost_sec:
            return "STALE"
        return "LOST"

    def is_telemetry_stale(self, now: Optional[float] = None) -> bool:
        return self.telemetry_status(now=now) in ("STALE", "LOST")

    def telemetry_rate_hz(self, now: Optional[float] = None) -> float:
        if len(self._telem_timestamps) < 2:
            return 0.0
        ref = time.monotonic() if now is None else float(now)
        if (ref - self._telem_timestamps[-1]) > self.critical_lost_sec:
            return 0.0
        span = self._telem_timestamps[-1] - self._telem_timestamps[0]
        if span <= 1e-4:
            return 0.0
        return (len(self._telem_timestamps) - 1) / span


class ControlLawMapper:
    """
    Maps the 2-button contextual UI selector + additive Fossen Feedforward toggle
    strictly onto the 3 validated backend controller codes in ros2_moos_bridge.py:
      - Base 'PID'                  -> 'PID'
      - Base 'LQRI' + FF OFF        -> 'LQRI'
      - Base 'LQRI' + FF ON         -> 'FF_LQRI'
    """

    @staticmethod
    def ui_to_backend(base_family: str, ff_enabled: bool = True) -> str:
        fam = str(base_family).upper().strip()
        if fam in ("LQRI", "LQR_I", "18-STATE LQR-I", "FF_LQRI"):
            return "FF_LQRI" if bool(ff_enabled) else "LQRI"
        return "PID"

    @staticmethod
    def backend_to_ui(backend_code: str, current_ff: bool = True) -> Tuple[str, bool]:
        norm = str(backend_code).upper().strip().replace("-", "_").replace("+", "_").replace(" ", "_")
        if norm in ("FF_LQRI", "PROPOSED_FF_LQRI", "FFLQRI"):
            return "LQRI", True
        if norm in ("LQRI", "LQR_I", "LQR"):
            return "LQRI", False
        return "PID", bool(current_ff)


def break_yaw_wrap_segments(
    times: List[float],
    angles_deg: List[float],
    jump_threshold_deg: float = 180.0,
) -> Tuple[List[float], List[float]]:
    """
    Inserts NaN segment breaks whenever consecutive 0..360 deg yaw samples wrap across 0 <-> 360.
    Guarantees clean Matplotlib curves without vertical jump artifacts.
    """
    if not times or not angles_deg or len(times) != len(angles_deg):
        return list(times), list(angles_deg)

    out_t: List[float] = [times[0]]
    out_y: List[float] = [angles_deg[0]]
    for idx in range(1, len(angles_deg)):
        prev_a = angles_deg[idx - 1]
        cur_a = angles_deg[idx]
        if math.isfinite(prev_a) and math.isfinite(cur_a) and abs(cur_a - prev_a) > jump_threshold_deg:
            mid_t = 0.5 * (times[idx - 1] + times[idx])
            out_t.append(mid_t)
            out_y.append(float("nan"))
        out_t.append(times[idx])
        out_y.append(cur_a)
    return out_t, out_y
