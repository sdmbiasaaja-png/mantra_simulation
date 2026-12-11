"""
Subsea Vehicle Health & Estimator Observability Formatter (Graceful SIM vs REAL Degradation).
Evaluates:
1. LEAK      : DRY (nominal) | LEAK DETECTED (critical priority #1) | N/A (SIM)
2. BATT      : V, A, %, estimated remaining time | warning < 25%, critical < 15% | SIM / N/A (SIM)
3. TEMP      : Enclosure / IMU Temp (°C) | warning > 60°C, critical > 75°C | N/A (SIM)
4. HEARTBEAT : Live telemetry/FCU stream rate (Hz) & LIVE / STALE / LOST status
5. EKF3 / OBS: Tracks USBL (pos_horiz), DVL (vel_horiz), Bar30 (depth), IMU (attitude)
               -> '12/12 FULL' when all 4 active, '10/12 POS DRIFT RISK' (amber) if USBL missing
"""

import math
from typing import Any, Dict, Optional, Tuple


class SubseaHealthModel:
    """Maintains latest sensor states and formats honest SIM/REAL badges without throwing exceptions."""

    def __init__(self, op_mode: str = "sim", nominal_capacity_ah: float = 18.0):
        self.op_mode = "real" if str(op_mode).lower() == "real" else "sim"
        self.nominal_capacity_ah = float(nominal_capacity_ah)

        self.leak_known: bool = False
        self.leak_detected: bool = False

        self.batt_known: bool = False
        self.batt_voltage: float = 0.0
        self.batt_current: float = 0.0
        self.batt_percent: Optional[float] = None

        self.temp_known: bool = False
        self.temp_celsius: float = 0.0

        self.ekf_known: bool = False
        self.usbl_lock: bool = False
        self.dvl_lock: bool = False
        self.bar30_lock: bool = False
        self.imu_lock: bool = False

    def update_leak(self, detected: bool) -> None:
        self.leak_known = True
        self.leak_detected = bool(detected)

    def update_battery(self, voltage: float, current: float = 0.0, percentage: Optional[float] = None) -> None:
        if not math.isfinite(voltage) or voltage <= 0.1:
            return
        self.batt_known = True
        self.batt_voltage = float(voltage)
        self.batt_current = abs(float(current)) if math.isfinite(current) else 0.0
        if percentage is not None and math.isfinite(percentage) and percentage >= 0.0:
            pct = float(percentage) * 100.0 if float(percentage) <= 1.05 else float(percentage)
            self.batt_percent = max(0.0, min(100.0, pct))
        else:
            # 4S Li-Ion / Blue Robotics 14.8V subsea battery curve approximation (12.8V..16.8V)
            est_pct = (self.batt_voltage - 12.8) / (16.8 - 12.8) * 100.0
            self.batt_percent = max(0.0, min(100.0, est_pct))

    def update_temperature(self, temp_c: float) -> None:
        if not math.isfinite(temp_c) or temp_c < -40.0 or temp_c > 150.0:
            return
        self.temp_known = True
        self.temp_celsius = float(temp_c)

    def update_ekf_locks(
        self,
        usbl: Optional[bool] = None,
        dvl: Optional[bool] = None,
        bar30: Optional[bool] = None,
        imu: Optional[bool] = None,
    ) -> None:
        self.ekf_known = True
        if usbl is not None:
            self.usbl_lock = bool(usbl)
        if dvl is not None:
            self.dvl_lock = bool(dvl)
        if bar30 is not None:
            self.bar30_lock = bool(bar30)
        if imu is not None:
            self.imu_lock = bool(imu)

    def format_leak_badge(self) -> Tuple[str, str]:
        if self.leak_known:
            if self.leak_detected:
                return "LEAK: DETECTED!", "critical"
            return "LEAK: DRY", "nominal"
        if self.op_mode == "sim":
            return "LEAK: N/A (SIM)", "sim"
        return "LEAK: NO SENSOR", "warning"

    def format_battery_badge(self) -> Tuple[str, str]:
        if not self.batt_known:
            if self.op_mode == "sim":
                return "BATT: N/A (SIM)", "sim"
            return "BATT: NO DATA", "warning"

        pct = self.batt_percent if self.batt_percent is not None else 0.0
        rem_str = "--m"
        if self.batt_current > 0.35:
            rem_hours = (self.nominal_capacity_ah * (pct / 100.0)) / self.batt_current
            rem_mins = int(max(0.0, min(999.0, rem_hours * 60.0)))
            rem_str = f"~{rem_mins}m"
        tag = " (SIM)" if self.op_mode == "sim" and self.batt_current < 0.05 else ""
        txt = f"BATT: {self.batt_voltage:.1f}V {self.batt_current:.1f}A {pct:.0f}% ({rem_str}){tag}"
        if pct < 15.0:
            return txt, "critical"
        if pct < 25.0:
            return txt, "warning"
        return txt, "nominal"

    def format_temp_badge(self) -> Tuple[str, str]:
        if not self.temp_known:
            if self.op_mode == "sim":
                return "TEMP: N/A (SIM)", "sim"
            return "TEMP: NO DATA", "neutral"
        txt = f"TEMP: {self.temp_celsius:.1f}°C"
        if self.temp_celsius >= 75.0:
            return txt, "critical"
        if self.temp_celsius >= 60.0:
            return txt, "warning"
        return txt, "nominal"

    def format_ekf_badge(self) -> Tuple[str, str]:
        if not self.ekf_known:
            if self.op_mode == "sim":
                return "EKF3: STANDBY (SIM)", "sim"
            return "EKF3: AWAITING LOCK", "warning"

        suffix = " (SIM)" if self.op_mode == "sim" else ""
        if self.usbl_lock and self.dvl_lock and self.bar30_lock and self.imu_lock:
            return f"EKF3: 12/12 FULL [USBL+DVL+BAR30+IMU]{suffix}", "nominal"
        if self.bar30_lock and self.imu_lock and not self.usbl_lock:
            return f"EKF3: 10/12 POS DRIFT RISK [NO USBL]{suffix}", "warning"
        active = []
        if self.usbl_lock:
            active.append("USBL")
        if self.dvl_lock:
            active.append("DVL")
        if self.bar30_lock:
            active.append("BAR30")
        if self.imu_lock:
            active.append("IMU")
        joined = "+".join(active) if active else "NONE"
        return f"EKF3: PARTIAL [{joined}]{suffix}", "warning"

    def snapshot_for_blackbox(self) -> Dict[str, Any]:
        return {
            "batt_v": self.batt_voltage if self.batt_known else None,
            "batt_a": self.batt_current if self.batt_known else None,
            "batt_pct": self.batt_percent if self.batt_known else None,
            "temp_c": self.temp_celsius if self.temp_known else None,
            "leak": self.leak_detected if self.leak_known else None,
        }
