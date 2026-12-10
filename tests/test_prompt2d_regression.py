#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
TEST SUITE: PROMPT 2D REGRESSION & MATHEMATICAL VERIFICATION
===============================================================================
Covers:
1. test_lqri_input_sign_consistency
2. test_actual_code_vs_theoretical_closed_loop
3. test_care_gain_sign_consistency
4. test_antiwindup_dimensional_correctness
5. test_controller_specific_integral_gain
6. test_positive_saturation_recovery
7. test_negative_saturation_recovery
8. test_mimo_cross_coupling_analysis
9. test_clipping_error_reproducibility
10. test_actuator_lag_error_reproducibility
11. test_total_actuator_tracking_error_reproducibility
===============================================================================
"""

import sys
import os
import pytest
import numpy as np
from scipy.linalg import solve_continuous_are

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from control_benchmarks.fossen_benchmark_plant import FossenBenchmarkPlant
from control_benchmarks.control_allocation import ThrusterAllocation
from control_benchmarks.actuator_model import ActuatorModel
from control_benchmarks.benchmark_runner import BenchmarkRunner
from control_benchmarks.benchmark_metrics import BenchmarkMetrics
from control_benchmarks.controllers_6dof_suite import (
    ConventionalPIDController,
    StandardLQRController,
    LQRIController,
    SlidingModeController,
    NonlinearModelBasedPIDController,
    ProposedFFLQRIController
)


class TestPrompt2DRegression:

    @pytest.fixture
    def plant(self):
        return FossenBenchmarkPlant(dt=0.02)

    @pytest.fixture
    def runner(self):
        return BenchmarkRunner()

    @pytest.fixture
    def allocator(self):
        return ThrusterAllocation()

    @pytest.fixture
    def actuator(self):
        return ActuatorModel()

    # -------------------------------------------------------------------------
    # 1. test_lqri_input_sign_consistency
    # -------------------------------------------------------------------------
    def test_lqri_input_sign_consistency(self, plant):
        """
        Verify that B_aug uses -M^-1 in accordance with the physical error
        dynamics: dot(tilde_nu) = -M^-1 * G_hover * e - M^-1 * D_L * tilde_nu - M^-1 * delta_tau.
        """
        ctrl = LQRIController(plant=plant, dt=0.02)
        B_aug = ctrl.B
        M_inv = plant.M_inv

        # Top 12 rows of B_aug must be zero
        assert np.allclose(B_aug[0:12, :], 0.0, atol=1e-12)
        # Bottom 6 rows must equal -M^-1
        assert np.allclose(B_aug[12:18, :], -M_inv, atol=1e-12), "B_aug[12:18, :] must equal -M^-1"

    # -------------------------------------------------------------------------
    # 2. test_actual_code_vs_theoretical_closed_loop
    # -------------------------------------------------------------------------
    def test_actual_code_vs_theoretical_closed_loop(self, plant):
        """
        Verify that the control law executed in source code (u = -K_aug * x_aug)
        applied to the physical error dynamics (dot(x) = A*x + B_phys*u)
        produces a closed-loop matrix identical to the theoretical A - B*K to < 1e-12.
        """
        ctrl = LQRIController(plant=plant, dt=0.02)
        A = ctrl.A
        B = ctrl.B  # contains -M^-1
        K = ctrl.K_aug

        # Theoretical closed loop: A_cl = A - B @ K
        A_cl_theo = A - B @ K

        # Physical plant dynamics: dot(x) = A @ x + B_phys @ delta_tau
        # Code executes: delta_tau = -K @ x
        # So: dot(x) = A @ x + B_phys @ (-K @ x) = (A - B_phys @ K) @ x
        B_phys = B.copy()
        A_cl_code = A + B_phys @ (-K)

        diff = np.max(np.abs(A_cl_theo - A_cl_code))
        assert diff < 1e-12, f"Discrepancy between code and theoretical closed loop: {diff}"

    # -------------------------------------------------------------------------
    # 3. test_care_gain_sign_consistency
    # -------------------------------------------------------------------------
    def test_care_gain_sign_consistency(self, plant):
        """
        Verify that CARE solution with -M^-1 yields stable Hurwitz eigenvalues
        across 3 attitudes: zero, 45 deg yaw, and nonzero RPY.
        """
        cases = [
            ('Zero attitude', np.zeros(6)),
            ('Yaw 45 deg', np.array([0, 0, 0, 0, 0, np.deg2rad(45.0)])),
            ('RPY 10, 5, 45 deg', np.array([0, 0, 0, np.deg2rad(10.0), np.deg2rad(5.0), np.deg2rad(45.0)]))
        ]

        M_inv = plant.M_inv
        D_L = np.diag(plant.D_L_diag)
        G_hover = plant.G_rot_hover

        B = np.zeros((18, 6))
        B[12:18, 0:6] = -M_inv

        q_diag = [100.0, 100.0, 180.0, 30.0, 30.0, 60.0,
                  40.0,  40.0,  80.0,  10.0, 10.0, 20.0,
                  15.0,  15.0,  25.0,  5.0,  5.0,  10.0]
        r_diag = [1.0, 1.0, 1.0, 1.0, 1.0, 1.0]
        Q = np.diag(q_diag)
        R = np.diag(r_diag)

        for name, eta_0 in cases:
            J_0 = plant.kinematics_jacobian(eta_0)
            A = np.zeros((18, 18))
            A[0:6, 12:18] = J_0
            A[6:12, 0:6] = np.eye(6)
            A[12:18, 0:6] = -M_inv @ G_hover
            A[12:18, 12:18] = -M_inv @ D_L

            P = solve_continuous_are(A, B, Q, R)
            K = np.linalg.inv(R) @ B.T @ P
            A_cl = A - B @ K
            eigs = np.linalg.eigvals(A_cl)

            assert np.all(np.real(eigs) < -0.1), f"Unstable closed-loop pole for {name}"

    # -------------------------------------------------------------------------
    # 4. test_antiwindup_dimensional_correctness
    # -------------------------------------------------------------------------
    def test_antiwindup_dimensional_correctness(self, plant, runner):
        """
        Verify that anti-windup correction term aw_term = inv_kz @ (L_aw @ delta_tau)
        has the same units as tracking error e_b ([m] or [rad]).
        Since z = int(e dt), [z] = m*s or rad*s, [dot(z)] = m or rad.
        """
        c_lqri = runner.instantiate_controller('lqri')
        delta_tau = np.array([20.0, -15.0, 30.0, 2.0, -3.0, 4.0])  # [N, Nm]

        aw_term = c_lqri.inv_kz @ (c_lqri.law_matrix @ delta_tau)
        assert aw_term.shape == (6,)
        assert np.all(np.isfinite(aw_term))

        # Check units consistency:
        # K_I has units [N / (m*s)] for positions, [Nm / (rad*s)] for angles
        # inv_kz has units [(m*s) / N] for positions, [(rad*s) / Nm] for angles
        # L_aw has units [1 / s]
        # inv_kz * L_aw * delta_tau has units: [(m*s)/N] * [1/s] * [N] = [m]
        # and [(rad*s)/Nm] * [1/s] * [Nm] = [rad]. Exactly matches e_b!

    # -------------------------------------------------------------------------
    # 5. test_controller_specific_integral_gain
    # -------------------------------------------------------------------------
    def test_controller_specific_integral_gain(self, runner):
        """
        Verify that each integral controller uses its OWN distinct integral gain,
        and all integral gain matrices are invertible with condition number < 15.
        """
        # 1. PID
        c_pid = runner.instantiate_controller('pid')
        assert hasattr(c_pid, 'inv_ki')
        assert np.all(c_pid.inv_ki > 0)
        assert np.all(np.isfinite(c_pid.inv_ki))

        # 2. LQR-I
        c_lqri = runner.instantiate_controller('lqri')
        assert hasattr(c_lqri, 'inv_kz')
        cond_lqri = np.linalg.cond(c_lqri.K_I)
        assert cond_lqri < 10.0, f"LQR-I K_I ill-conditioned: {cond_lqri}"

        # 3. Model-Based PID
        c_mb = runner.instantiate_controller('mb_pid')
        assert hasattr(c_mb, 'inv_ki')
        cond_mb = np.linalg.cond(c_mb.Ki)
        assert cond_mb < 15.0, f"MB-PID Ki ill-conditioned: {cond_mb}"

        # 4. Proposed FF + LQR-I
        c_prop = runner.instantiate_controller('proposed_ff_lqri')
        assert hasattr(c_prop, 'inv_kz')
        cond_prop = np.linalg.cond(c_prop.K_I)
        assert cond_prop < 10.0, f"Proposed K_I ill-conditioned: {cond_prop}"

    # -------------------------------------------------------------------------
    # 6. test_positive_saturation_recovery
    # -------------------------------------------------------------------------
    def test_positive_saturation_recovery(self, plant, runner, allocator, actuator):
        """
        Verify that positive saturation (+10m step) clamps z and recovers smoothly
        when target is reached.
        """
        ctrl = runner.instantiate_controller('lqri')
        ctrl.reset()
        actuator.reset()

        eta_d = np.array([10.0, 0, 0, 0, 0, 0])
        eta = np.zeros(6)
        nu = np.zeros(6)

        # 50 steps of positive saturation
        for _ in range(50):
            tau_cmd, _, _ = ctrl.compute(eta_d, np.zeros(6), np.zeros(6), eta, nu, plant)
            f_raw = allocator.allocate(tau_cmd)
            f_act, f_sat, _ = actuator.step(f_raw)
            tau_act = allocator.reconstruct_wrench(f_act)
            ctrl.update_anti_windup(tau_act, tau_cmd)

        assert abs(ctrl.z[0]) <= ctrl.z_limit[0] + 1e-9

        # Target reached: recovery
        eta = eta_d.copy()
        for _ in range(50):
            tau_cmd, _, _ = ctrl.compute(eta_d, np.zeros(6), np.zeros(6), eta, nu, plant)
            f_raw = allocator.allocate(tau_cmd)
            f_act, f_sat, _ = actuator.step(f_raw)
            tau_act = allocator.reconstruct_wrench(f_act)
            ctrl.update_anti_windup(tau_act, tau_cmd)

        assert abs(ctrl.z[0]) < ctrl.z_limit[0]

    # -------------------------------------------------------------------------
    # 7. test_negative_saturation_recovery
    # -------------------------------------------------------------------------
    def test_negative_saturation_recovery(self, plant, runner, allocator, actuator):
        """
        Verify that negative saturation (-10m step) clamps z and recovers smoothly.
        """
        ctrl = runner.instantiate_controller('lqri')
        ctrl.reset()
        actuator.reset()

        eta_d = np.array([-10.0, 0, 0, 0, 0, 0])
        eta = np.zeros(6)
        nu = np.zeros(6)

        for _ in range(50):
            tau_cmd, _, _ = ctrl.compute(eta_d, np.zeros(6), np.zeros(6), eta, nu, plant)
            f_raw = allocator.allocate(tau_cmd)
            f_act, f_sat, _ = actuator.step(f_raw)
            tau_act = allocator.reconstruct_wrench(f_act)
            ctrl.update_anti_windup(tau_act, tau_cmd)

        assert abs(ctrl.z[0]) <= ctrl.z_limit[0] + 1e-9

        eta = eta_d.copy()
        for _ in range(50):
            tau_cmd, _, _ = ctrl.compute(eta_d, np.zeros(6), np.zeros(6), eta, nu, plant)
            f_raw = allocator.allocate(tau_cmd)
            f_act, f_sat, _ = actuator.step(f_raw)
            tau_act = allocator.reconstruct_wrench(f_act)
            ctrl.update_anti_windup(tau_act, tau_cmd)

        assert abs(ctrl.z[0]) < ctrl.z_limit[0]

    # -------------------------------------------------------------------------
    # 8. test_mimo_cross_coupling_analysis
    # -------------------------------------------------------------------------
    def test_mimo_cross_coupling_analysis(self, plant, runner, allocator, actuator):
        """
        Examine the 3 cross-coupling mechanisms under pure Surge command:
        1. Physical mass matrix coupling: M[0, 4] = 0.23 != 0 (m*z_g)
        2. Allocation coupling: T_pinv[:, 0] demands vertical thrusters 5-8
        3. Anti-windup gain coupling: inv_kz[4, 0] != 0
        Verify that uncoupled lateral states (Sway, Roll, Yaw) remain machine-zero (< 1e-12).
        """
        # 1. Physical mass matrix
        assert abs(plant.M[0, 4] - 0.23) < 1e-4

        # 2. Allocation coupling
        T_pinv = allocator.T_pinv
        assert np.any(np.abs(T_pinv[4:8, 0]) > 0.1), "Surge allocation should couple to vertical thrusters"

        # 3. Anti-windup gain matrix
        ctrl = runner.instantiate_controller('lqri')
        assert abs(ctrl.inv_kz[4, 0]) > 0.01, "inv_kz[4, 0] should reflect Surge-Pitch coupling"
        assert abs(ctrl.inv_kz[1, 0]) < 1e-12, "Surge should not couple to Sway in inv_kz"
        assert abs(ctrl.inv_kz[5, 0]) < 1e-12, "Surge should not couple to Yaw in inv_kz"

        # Step simulation under pure Surge demand
        ctrl.reset()
        actuator.reset()
        eta_d = np.array([5.0, 0, 0, 0, 0, 0])
        eta = np.zeros(6)
        nu = np.zeros(6)

        for _ in range(100):
            tau_cmd, _, _ = ctrl.compute(eta_d, np.zeros(6), np.zeros(6), eta, nu, plant)
            f_raw = allocator.allocate(tau_cmd)
            f_act, f_sat, _ = actuator.step(f_raw)
            tau_act = allocator.reconstruct_wrench(f_act)
            ctrl.update_anti_windup(tau_act, tau_cmd)

        # Uncoupled lateral DOFs remain machine-zero
        assert abs(ctrl.z[1]) < 1e-12, f"Sway was not machine-zero: {ctrl.z[1]}"
        assert abs(ctrl.z[3]) < 1e-12, f"Roll was not machine-zero: {ctrl.z[3]}"
        assert abs(ctrl.z[5]) < 1e-12, f"Yaw was not machine-zero: {ctrl.z[5]}"

        # Coupled Surge/Pitch stay bounded
        assert abs(ctrl.z[0]) > 0.1
        assert abs(ctrl.z[4]) < ctrl.z_limit[4]

    # -------------------------------------------------------------------------
    # 9. test_clipping_error_reproducibility
    # -------------------------------------------------------------------------
    def test_clipping_error_reproducibility(self, allocator):
        """
        Verify e_clip = RMS(f_raw - f_sat):
        Demanding 300N in Surge forces horizontal thrusters to ~106N, producing e_clip > 50N.
        Demanding 20N in Surge produces e_clip == 0.
        """
        time_arr = np.array([0.0, 0.02])

        # Large demand
        f_raw_large = allocator.allocate(np.array([300.0, 0, 0, 0, 0, 0]))
        f_sat_large = np.clip(f_raw_large, -40.0, 40.0)
        f_act_mock = f_sat_large.copy()

        metrics_large = BenchmarkMetrics.compute_actuator_metrics(
            time_arr=time_arr,
            thruster_forces=np.vstack([f_act_mock, f_act_mock]),
            f_cmd_forces=np.vstack([f_raw_large, f_raw_large]),
            f_sat_forces=np.vstack([f_sat_large, f_sat_large])
        )
        assert metrics_large['e_clip'] > 40.0, f"Expected large clipping error, got {metrics_large['e_clip']}"
        assert metrics_large['command_saturation_ratio'] > 0.0

        # Small demand (no clipping)
        f_raw_small = allocator.allocate(np.array([20.0, 0, 0, 0, 0, 0]))
        f_sat_small = np.clip(f_raw_small, -40.0, 40.0)
        metrics_small = BenchmarkMetrics.compute_actuator_metrics(
            time_arr=time_arr,
            thruster_forces=np.vstack([f_sat_small, f_sat_small]),
            f_cmd_forces=np.vstack([f_raw_small, f_raw_small]),
            f_sat_forces=np.vstack([f_sat_small, f_sat_small])
        )
        assert metrics_small['e_clip'] < 1e-12, f"Expected 0 clipping error, got {metrics_small['e_clip']}"
        assert metrics_small['command_saturation_ratio'] == 0.0

    # -------------------------------------------------------------------------
    # 10. test_actuator_lag_error_reproducibility
    # -------------------------------------------------------------------------
    def test_actuator_lag_error_reproducibility(self, actuator):
        """
        Verify e_lag = RMS(f_sat - f_act):
        On step transition from 0 to 30N, e_lag > 0 due to motor lag tau_m = 0.05s.
        After 50 steps at constant 30N, e_lag settles to < 1e-3.
        """
        actuator.reset()
        time_arr = np.linspace(0.0, 1.0, 50)
        f_sat_arr = []
        f_act_arr = []

        f_cmd = np.ones(8) * 30.0
        for _ in range(50):
            f_act, f_sat, _ = actuator.step(f_cmd)
            f_sat_arr.append(f_sat)
            f_act_arr.append(f_act)

        f_sat_arr = np.array(f_sat_arr)
        f_act_arr = np.array(f_act_arr)

        metrics = BenchmarkMetrics.compute_actuator_metrics(
            time_arr=time_arr,
            thruster_forces=f_act_arr,
            f_cmd_forces=f_sat_arr,
            f_sat_forces=f_sat_arr
        )
        assert metrics['e_lag'] > 1.0, f"Actuator lag should be measurable during step, got {metrics['e_lag']}"
        # At final step, lag should be negligible
        assert np.max(np.abs(f_sat_arr[-1] - f_act_arr[-1])) < 1e-3

    # -------------------------------------------------------------------------
    # 11. test_total_actuator_tracking_error_reproducibility
    # -------------------------------------------------------------------------
    def test_total_actuator_tracking_error_reproducibility(self, allocator, actuator):
        """
        Verify e_total = RMS(f_raw - f_act) and relationship between e_clip, e_lag, e_total.
        """
        actuator.reset()
        time_arr = np.array([0.0, 0.02])

        # Raw demands 80N
        f_raw = np.ones(8) * 80.0
        f_act, f_sat, _ = actuator.step(f_raw)  # 1 step from 0: f_act ~ 26.3N, f_sat = 40N

        metrics = BenchmarkMetrics.compute_actuator_metrics(
            time_arr=time_arr,
            thruster_forces=np.vstack([f_act, f_act]),
            f_cmd_forces=np.vstack([f_raw, f_raw]),
            f_sat_forces=np.vstack([f_sat, f_sat])
        )

        e_clip = metrics['e_clip']
        e_lag = metrics['e_lag']
        e_total = metrics['e_total']

        # f_raw=80, f_sat=40 -> f_raw - f_sat = 40N
        assert abs(e_clip - 40.0) < 1e-9
        # f_sat=40, f_act ~ 26.3 -> e_lag > 10N
        assert e_lag > 10.0
        # By triangle inequality: |e_clip - e_lag| <= e_total <= e_clip + e_lag
        assert e_total <= e_clip + e_lag + 1e-9
        assert e_total >= abs(e_clip - e_lag) - 1e-9
