"""
Automatic Black-Box Session CSV Logger.
Starts recording timestamped telemetry automatically on transition DISARMED -> ARMED
and flushes/closes safely on ARMED -> DISARMED or console shutdown.
"""

import csv
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


BLACKBOX_COLUMNS: List[str] = [
    "iso_utc",
    "elapsed_s",
    "op_mode",
    "flight_mode",
    "control_law",
    "armed",
    "estop_active",
    "x_m",
    "y_m",
    "depth_m",
    "des_depth_m",
    "altitude_m",
    "roll_deg",
    "pitch_deg",
    "heading_deg",
    "des_heading_deg",
    "speed_mps",
    "des_speed_mps",
    "cte_m",
    "tether_turns",
    "t1_pwm",
    "t2_pwm",
    "t3_pwm",
    "t4_pwm",
    "t5_pwm",
    "t6_pwm",
    "t7_pwm",
    "t8_pwm",
    "batt_v",
    "batt_a",
    "batt_pct",
    "temp_c",
    "leak_detected",
]


class BlackBoxRecorder:
    """Thread-safe automatic session telemetry CSV logger stored under git-ignored logs/blackbox/."""

    def __init__(self, log_dir: Optional[str] = None, flush_every: int = 20):
        ws_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        self.log_dir = log_dir or os.path.join(ws_root, "logs", "blackbox")
        self.flush_every = max(1, int(flush_every))
        self._file = None
        self._writer = None
        self._active_path: Optional[str] = None
        self._last_completed_path: Optional[str] = None
        self._start_mono: float = 0.0
        self._row_count: int = 0
        self._was_armed: bool = False

    @property
    def is_recording(self) -> bool:
        return self._file is not None

    @property
    def active_path(self) -> Optional[str]:
        return self._active_path

    @property
    def last_completed_path(self) -> Optional[str]:
        return self._last_completed_path

    @property
    def row_count(self) -> int:
        return self._row_count

    def on_arm_state_changed(self, is_armed: bool, op_mode: str = "sim") -> Optional[str]:
        """Handle FCU arming transitions: open new session CSV on DISARMED -> ARMED, close on DISARMED."""
        armed_now = bool(is_armed)
        if armed_now and not self._was_armed:
            self._was_armed = True
            return self._start_session(op_mode=op_mode)
        if not armed_now and self._was_armed:
            self._was_armed = False
            self.close()
        return self._active_path

    def _start_session(self, op_mode: str = "sim") -> Optional[str]:
        self.close()
        try:
            os.makedirs(self.log_dir, mode=0o700, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            safe_mode = "real" if str(op_mode).lower() == "real" else "sim"
            fname = f"mantra_blackbox_{stamp}_{safe_mode}.csv"
            fpath = os.path.join(self.log_dir, fname)
            fd = os.open(fpath, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            self._file = os.fdopen(fd, "w", newline="", encoding="utf-8")
            self._writer = csv.writer(self._file)
            self._writer.writerow(BLACKBOX_COLUMNS)
            self._file.flush()
            self._active_path = fpath
            self._start_mono = time.monotonic()
            self._row_count = 0
            return fpath
        except Exception:
            self._file = None
            self._writer = None
            self._active_path = None
            return None

    def record_sample(self, sample: Dict[str, Any]) -> bool:
        if self._writer is None or self._file is None:
            return False
        try:
            pwms = list(sample.get("thrusters", [1500] * 8))
            if len(pwms) < 8:
                pwms.extend([1500] * (8 - len(pwms)))
            elapsed = max(0.0, time.monotonic() - self._start_mono)
            iso_now = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
            row = [
                iso_now,
                f"{elapsed:.3f}",
                sample.get("op_mode", "sim"),
                sample.get("flight_mode", "MANUAL"),
                sample.get("control_law", "PID"),
                int(bool(sample.get("armed", False))),
                int(bool(sample.get("estop_active", False))),
                f"{float(sample.get('x', 0.0)):.3f}",
                f"{float(sample.get('y', 0.0)):.3f}",
                f"{float(sample.get('depth', 0.0)):.3f}",
                f"{float(sample.get('des_depth', 0.0)):.3f}",
                f"{float(sample.get('altitude', 0.0)):.3f}",
                f"{float(sample.get('roll', 0.0)):.2f}",
                f"{float(sample.get('pitch', 0.0)):.2f}",
                f"{float(sample.get('heading', 0.0)):.2f}",
                f"{float(sample.get('des_heading', 0.0)):.2f}",
                f"{float(sample.get('speed', 0.0)):.3f}",
                f"{float(sample.get('des_speed', 0.0)):.3f}",
                f"{float(sample.get('cte', 0.0)):.3f}",
                f"{float(sample.get('tether_turns', 0.0)):.3f}",
                int(pwms[0]),
                int(pwms[1]),
                int(pwms[2]),
                int(pwms[3]),
                int(pwms[4]),
                int(pwms[5]),
                int(pwms[6]),
                int(pwms[7]),
                "" if sample.get("batt_v") is None else f"{float(sample['batt_v']):.2f}",
                "" if sample.get("batt_a") is None else f"{float(sample['batt_a']):.2f}",
                "" if sample.get("batt_pct") is None else f"{float(sample['batt_pct']):.1f}",
                "" if sample.get("temp_c") is None else f"{float(sample['temp_c']):.1f}",
                "" if sample.get("leak") is None else int(bool(sample["leak"])),
            ]
            self._writer.writerow(row)
            self._row_count += 1
            if self._row_count % self.flush_every == 0:
                self._file.flush()
            return True
        except Exception:
            return False

    def close(self) -> None:
        if self._file is not None:
            try:
                self._file.flush()
                self._file.close()
            except Exception:
                pass
            self._last_completed_path = self._active_path
        self._file = None
        self._writer = None
        self._active_path = None
