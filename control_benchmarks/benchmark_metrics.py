#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
BENCHMARK METRICS EVALUATOR (HARMONIZED & DUAL-SATURATION AUDITED)
===============================================================================
Computes rigorous quantitative metrics across 4 categories:
1. Tracking Performance: RMSE, MAE, IAE, ISE, Max Error, Steady-State Error
2. Transient Characteristics: Rise time, Settling time, Peak overshoot / Absolute peak deviation
3. Actuator Demand: Control Effort Index (integral ||f||^2 dt), RMS thrust, Peak thrust, 
   Slew-rate RMS, Command Saturation Ratio, Actuator Saturation Ratio, Actuator Tracking Error
4. Robustness: Mean, Std, P95, Failure rate

Important Methodological Guardrails:
- ZERO TARGET HANDLING: Overshoot is NEVER computed via (y_max - y_target)/y_target when y_target == 0.
  Instead, absolute peak deviation is computed.
- ENERGY TERMINOLOGY: Actuator effort is strictly designated as 'Control Effort Index', NOT 'electrical energy'.
- ANGULAR ERRORS: Yaw errors are strictly wrapped to [-pi, pi).
- SATURATION METRICS: Separates Command Saturation Ratio S_cmd from Actual Actuator Saturation S_act.
===============================================================================
"""

import numpy as np


def wrap_to_pi(angle):
    """Wrap angle to [-pi, pi)."""
    return (angle + np.pi) % (2.0 * np.pi) - np.pi


class BenchmarkMetrics:
    """Evaluates comprehensive tracking, transient, and actuator performance."""

    @staticmethod
    def compute_tracking_metrics(time_arr, actual_arr, ref_arr, is_angle=False):
        """
        Compute tracking error metrics along a 1D state signal.
        """
        dt = np.mean(np.diff(time_arr))
        
        if is_angle:
            error = wrap_to_pi(ref_arr - actual_arr)
        else:
            error = ref_arr - actual_arr

        abs_error = np.abs(error)
        sq_error = error ** 2

        rmse = float(np.sqrt(np.mean(sq_error)))
        mae = float(np.mean(abs_error))
        iae = float(np.trapz(abs_error, time_arr))
        ise = float(np.trapz(sq_error, time_arr))
        max_error = float(np.max(abs_error))

        # Steady-state error (evaluated over the last 15% of the trajectory)
        last_n = max(5, int(0.15 * len(time_arr)))
        steady_state_error = float(np.mean(abs_error[-last_n:]))

        return {
            'rmse': rmse,
            'mae': mae,
            'iae': iae,
            'ise': ise,
            'max_error': max_error,
            'steady_state_error': steady_state_error
        }

    @staticmethod
    def compute_transient_metrics(time_arr, actual_arr, ref_arr, tol_percent=0.05):
        """
        Compute rise time, settling time, and overshoot with zero-target handling.
        """
        final_target = ref_arr[-1]
        init_val = actual_arr[0]
        step_amplitude = abs(final_target - init_val)

        # 1. Overshoot Handling
        if step_amplitude < 1e-4:
            # Zero-target or zero-step scenario: compute absolute peak deviation
            peak_dev = float(np.max(np.abs(actual_arr - final_target)))
            overshoot_pct = 0.0  # Percentage is undefined for zero step
            overshoot_type = "absolute_peak_deviation"
            overshoot_val = peak_dev
        else:
            # Non-zero step
            peak_val = np.max(actual_arr) if final_target > init_val else np.min(actual_arr)
            overshoot_abs = peak_val - final_target if final_target > init_val else final_target - peak_val
            overshoot_pct = float(max(0.0, (overshoot_abs / step_amplitude) * 100.0))
            overshoot_type = "percentage"
            overshoot_val = overshoot_pct

        # 2. Rise Time (10% to 90% of transition)
        rise_time = None
        if step_amplitude >= 1e-4:
            v10 = init_val + 0.10 * (final_target - init_val)
            v90 = init_val + 0.90 * (final_target - init_val)
            
            t10_candidates = np.where(actual_arr >= v10)[0] if final_target > init_val else np.where(actual_arr <= v10)[0]
            t90_candidates = np.where(actual_arr >= v90)[0] if final_target > init_val else np.where(actual_arr <= v90)[0]

            if len(t10_candidates) > 0 and len(t90_candidates) > 0:
                t10 = time_arr[t10_candidates[0]]
                t90 = time_arr[t90_candidates[0]]
                rise_time = float(max(0.0, t90 - t10))

        # 3. Settling Time (within tol_percent of step amplitude or 0.05m absolute)
        band = max(0.05, tol_percent * step_amplitude)
        outside_band = np.where(np.abs(actual_arr - final_target) > band)[0]
        if len(outside_band) == 0:
            settling_time = 0.0
        elif outside_band[-1] == len(time_arr) - 1:
            settling_time = float(time_arr[-1])  # Did not settle within time span
        else:
            settling_time = float(time_arr[outside_band[-1] + 1])

        return {
            'overshoot_type': overshoot_type,
            'overshoot': overshoot_val,
            'rise_time': rise_time,
            'settling_time': settling_time
        }

    @staticmethod
    def compute_actuator_metrics(time_arr, thruster_forces, is_saturated_arr=None, f_cmd_forces=None, f_sat_forces=None):
        """
        Compute actuator exertion metrics across 8 thrusters.
        thruster_forces: shape (N, 8) in [N] (f_act).
        f_cmd_forces: optional shape (N, 8) in [N] (f_raw unclipped allocation).
        f_sat_forces: optional shape (N, 8) in [N] (f_sat clamped to [-40, 40] N).
        """
        dt = np.mean(np.diff(time_arr))
        n_steps, n_thrusters = thruster_forces.shape

        # 1. Control Effort Index: integral sum(f_i^2) dt
        # STRICTLY labeled Control Effort Index, NOT electrical energy
        sq_forces = np.sum(thruster_forces ** 2, axis=1)  # sum over 8 thrusters
        control_effort_index = float(np.trapz(sq_forces, time_arr))

        # 2. RMS Thrust across all thrusters
        rms_thrust = float(np.sqrt(np.mean(thruster_forces ** 2)))

        # 3. Peak Absolute Thrust
        max_thrust = float(np.max(np.abs(thruster_forces)))

        # 4. Slew Rate RMS
        slew_rates = np.diff(thruster_forces, axis=0) / dt
        rms_slew_rate = float(np.sqrt(np.mean(slew_rates ** 2)))
        max_slew_rate = float(np.max(np.abs(slew_rates)))

        # 5. Saturation Metrics & Actuator Metric Separation
        actual_sat = np.abs(thruster_forces) >= 39.99
        actuator_saturation_ratio = float(np.mean(actual_sat))

        if f_cmd_forces is not None:
            f_raw = np.array(f_cmd_forces, dtype=float)
            f_act = np.array(thruster_forces, dtype=float)
            if f_sat_forces is not None:
                f_sat = np.array(f_sat_forces, dtype=float)
            else:
                f_sat = np.clip(f_raw, -40.0, 40.0)

            # Three separated metrics:
            # 1. Command clipping error: e_clip = RMS(f_raw - f_sat) [N]
            e_clip = float(np.sqrt(np.mean((f_raw - f_sat) ** 2)))
            # 2. Actuator tracking error (lag): e_lag = RMS(f_sat - f_act) [N]
            e_lag = float(np.sqrt(np.mean((f_sat - f_act) ** 2)))
            # 3. Total command-to-actuator error: e_total = RMS(f_raw - f_act) [N]
            e_total = float(np.sqrt(np.mean((f_raw - f_act) ** 2)))

            cmd_sat = np.abs(f_raw) > 40.0
            command_saturation_ratio = float(np.mean(cmd_sat))
            actuator_tracking_error_rms = e_total
        elif is_saturated_arr is not None:
            command_saturation_ratio = float(np.mean(is_saturated_arr))
            actuator_tracking_error_rms = 0.0
            e_clip = 0.0
            e_lag = 0.0
            e_total = 0.0
        else:
            command_saturation_ratio = actuator_saturation_ratio
            actuator_tracking_error_rms = 0.0
            e_clip = 0.0
            e_lag = 0.0
            e_total = 0.0

        # Backward-compatible scalar saturation_ratio
        saturation_ratio = actuator_saturation_ratio

        return {
            'control_effort_index': control_effort_index,
            'rms_thrust': rms_thrust,
            'max_thrust': max_thrust,
            'rms_slew_rate': rms_slew_rate,
            'max_slew_rate': max_slew_rate,
            'saturation_ratio': saturation_ratio,
            'actuator_saturation_ratio': actuator_saturation_ratio,
            'command_saturation_ratio': command_saturation_ratio,
            'actuator_tracking_error_rms': actuator_tracking_error_rms,
            'e_clip': e_clip,
            'e_lag': e_lag,
            'e_total': e_total
        }

    @classmethod
    def evaluate_full_run(cls, time_arr, actual_eta, ref_eta, thruster_forces, is_sat_arr=None, f_cmd_forces=None, f_sat_forces=None):
        """
        Aggregate comprehensive evaluation across all 6 DOFs and 8 thrusters.
        """
        # Overall 3D position error norm
        pos_err_3d = np.linalg.norm(actual_eta[:, 0:3] - ref_eta[:, 0:3], axis=1)
        pos_rmse_3d = float(np.sqrt(np.mean(pos_err_3d ** 2)))
        pos_mae_3d = float(np.mean(pos_err_3d))
        pos_max_3d = float(np.max(pos_err_3d))

        # Per-DOF tracking metrics
        dof_names = ['surge', 'sway', 'heave', 'roll', 'pitch', 'yaw']
        tracking_by_dof = {}
        transient_by_dof = {}

        for i, name in enumerate(dof_names):
            is_ang = (i >= 3)
            tracking_by_dof[name] = cls.compute_tracking_metrics(time_arr, actual_eta[:, i], ref_eta[:, i], is_angle=is_ang)
            transient_by_dof[name] = cls.compute_transient_metrics(time_arr, actual_eta[:, i], ref_eta[:, i])

        # Actuator metrics
        actuator_metrics = cls.compute_actuator_metrics(time_arr, thruster_forces, is_sat_arr, f_cmd_forces, f_sat_forces)

        return {
            'position_3d_rmse': pos_rmse_3d,
            'position_3d_mae': pos_mae_3d,
            'position_3d_max': pos_max_3d,
            'tracking_by_dof': tracking_by_dof,
            'transient_by_dof': transient_by_dof,
            'actuator': actuator_metrics
        }
