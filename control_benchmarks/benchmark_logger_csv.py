#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
BENCHMARK CSV LOGGER
===============================================================================
Comprehensive dynamic tabular logger recording all physical, control, actuator,
and disturbance signals per simulation time step.

Logged Columns:
- timestamp: Simulation time [s]
- actual_eta [6]: [x, y, z, phi, theta, psi] in NED
- ref_eta [6]: [x_d, y_d, z_d, phi_d, theta_d, psi_d] in NED
- body_velocity [6]: [u, v, w, p, q, r] in BODY
- tau_commanded [6]: [X, Y, Z, K, M, N] commanded wrench
- tau_applied [6]: [X, Y, Z, K, M, N] reconstructed applied wrench
- thruster_forces [8]: [f1 to f8] actual forces in Newtons
- ocean_current_ned [3]: [u_c, v_c, w_c] in NED
- tracking_error [6]: [e_x, e_y, e_z, e_phi, e_theta, e_psi]
- pos_error_3d: sqrt(e_x^2 + e_y^2 + e_z^2)
- saturation_ratio: fraction of saturated thrusters
- controller_name: string label
- scenario_id: string label
===============================================================================
"""

import os
import csv
import numpy as np


class BenchmarkLoggerCSV:
    """Tabular logger and CSV exporter for 6-DOF ROV benchmark data."""

    HEADER = [
        "timestamp",
        # Actual pose (6)
        "eta_x", "eta_y", "eta_z", "eta_phi", "eta_theta", "eta_psi",
        # Reference pose (6)
        "ref_x", "ref_y", "ref_z", "ref_phi", "ref_theta", "ref_psi",
        # Body velocity (6)
        "nu_u", "nu_v", "nu_w", "nu_p", "nu_q", "nu_r",
        # Commanded wrench (6)
        "tau_cmd_X", "tau_cmd_Y", "tau_cmd_Z", "tau_cmd_K", "tau_cmd_M", "tau_cmd_N",
        # Actual applied wrench (6)
        "tau_act_X", "tau_act_Y", "tau_act_Z", "tau_act_K", "tau_act_M", "tau_act_N",
        # Thruster forces (8)
        "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8",
        # Current disturbance (3)
        "current_ned_x", "current_ned_y", "current_ned_z",
        # Tracking error (6)
        "err_x", "err_y", "err_z", "err_phi", "err_theta", "err_psi",
        # Summary scalars
        "pos_err_3d",
        "saturation_ratio",
        # Commanded Thruster forces (8)
        "f_cmd1", "f_cmd2", "f_cmd3", "f_cmd4", "f_cmd5", "f_cmd6", "f_cmd7", "f_cmd8",
        # Actuator disparity errors (2)
        "e_clip", "e_lag",
        "controller_name",
        "scenario_id"
    ]

    def __init__(self, controller_name="Controller", scenario_id="S0"):
        self.controller_name = str(controller_name)
        self.scenario_id = str(scenario_id)
        self.records = []
        self.f_raw_history = []
        self.f_sat_history = []

    def reset(self, controller_name=None, scenario_id=None):
        if controller_name is not None:
            self.controller_name = str(controller_name)
        if scenario_id is not None:
            self.scenario_id = str(scenario_id)
        self.records.clear()
        self.f_raw_history.clear()
        self.f_sat_history.clear()

    def log_step(self, t, eta, ref_eta, nu, tau_cmd, tau_act, f_act, current_ned, is_sat=None, f_raw=None, f_sat=None):
        """Append one time step entry to the log buffer."""
        err_pos = ref_eta[0:3] - eta[0:3]
        err_att = ref_eta[3:6] - eta[3:6]
        # wrap yaw error
        err_att[2] = (err_att[2] + np.pi) % (2.0 * np.pi) - np.pi
        err_6 = np.concatenate([err_pos, err_att])

        pos_err_3d = float(np.linalg.norm(err_pos))

        if is_sat is not None:
            sat_ratio = float(np.mean(is_sat))
        else:
            sat_ratio = float(np.mean(np.abs(f_act) >= 39.99))

        curr_3 = current_ned[0:3] if current_ned is not None else np.zeros(3, dtype=float)

        if f_raw is not None:
            raw_arr = np.array(f_raw, dtype=float)
            self.f_raw_history.append(raw_arr.copy())
        else:
            raw_arr = np.array(f_act, dtype=float)

        if f_sat is not None:
            sat_arr = np.array(f_sat, dtype=float)
            self.f_sat_history.append(sat_arr.copy())
        else:
            sat_arr = np.clip(raw_arr, -40.0, 40.0)

        step_e_clip = float(np.sqrt(np.mean((raw_arr - sat_arr) ** 2)))
        step_e_lag = float(np.sqrt(np.mean((sat_arr - f_act) ** 2)))

        row = [
            round(float(t), 4),
            # Actual eta
            float(eta[0]), float(eta[1]), float(eta[2]), float(eta[3]), float(eta[4]), float(eta[5]),
            # Ref eta
            float(ref_eta[0]), float(ref_eta[1]), float(ref_eta[2]), float(ref_eta[3]), float(ref_eta[4]), float(ref_eta[5]),
            # Nu
            float(nu[0]), float(nu[1]), float(nu[2]), float(nu[3]), float(nu[4]), float(nu[5]),
            # Tau cmd
            float(tau_cmd[0]), float(tau_cmd[1]), float(tau_cmd[2]), float(tau_cmd[3]), float(tau_cmd[4]), float(tau_cmd[5]),
            # Tau act
            float(tau_act[0]), float(tau_act[1]), float(tau_act[2]), float(tau_act[3]), float(tau_act[4]), float(tau_act[5]),
            # 8 thrusters (actual)
            float(f_act[0]), float(f_act[1]), float(f_act[2]), float(f_act[3]),
            float(f_act[4]), float(f_act[5]), float(f_act[6]), float(f_act[7]),
            # Current NED
            float(curr_3[0]), float(curr_3[1]), float(curr_3[2]),
            # Error
            float(err_6[0]), float(err_6[1]), float(err_6[2]), float(err_6[3]), float(err_6[4]), float(err_6[5]),
            # Scalars
            pos_err_3d,
            sat_ratio,
            # 8 Commanded Thruster forces (f_raw)
            float(raw_arr[0]), float(raw_arr[1]), float(raw_arr[2]), float(raw_arr[3]),
            float(raw_arr[4]), float(raw_arr[5]), float(raw_arr[6]), float(raw_arr[7]),
            # Disparity metrics per step
            step_e_clip,
            step_e_lag,
            self.controller_name,
            self.scenario_id
        ]
        self.records.append(row)

    def save_csv(self, filepath):
        """Export buffered records to a CSV file."""
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        with open(filepath, mode='w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(self.HEADER)
            writer.writerows(self.records)

    def to_numpy_dict(self):
        """Convert recorded history to structured numpy arrays for analysis."""
        if not self.records:
            return {}

        data = np.array([r[:-2] for r in self.records], dtype=float)
        res = {
            'time': data[:, 0],
            'eta': data[:, 1:7],
            'ref_eta': data[:, 7:13],
            'nu': data[:, 13:19],
            'tau_cmd': data[:, 19:25],
            'tau_act': data[:, 25:31],
            'thrusters': data[:, 31:39],
            'current_ned': data[:, 39:42],
            'tracking_error': data[:, 42:48],
            'pos_err_3d': data[:, 48],
            'saturation_ratio': data[:, 49],
            'f_cmd': data[:, 50:58],
            'e_clip_step': data[:, 58],
            'e_lag_step': data[:, 59]
        }
        if self.f_raw_history:
            res['f_raw'] = np.array(self.f_raw_history, dtype=float)
        if self.f_sat_history:
            res['f_sat'] = np.array(self.f_sat_history, dtype=float)
        return res
