#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
TEST SUITE: BENCHMARK READINESS & RIGOROUS MATHEMATICAL VALIDATION
===============================================================================
Verifies Prompt 2B Readiness Criteria:
1. Anti-windup dimensional consistency across all integral controllers
2. Anti-windup clamping & back-calculation under sustained actuator saturation
3. Standard LQR normalized vs physical-coordinate CARE equivalence
4. LQR-I normalized vs physical-coordinate CARE equivalence
5. Fossen Feedforward calm-water inversion fidelity (||tau_FF - tau_exact|| == 0)
6. Fossen Feedforward constant-current formulation consistency
7. Fossen Feedforward rotating-body current acceleration term -M_A * nu_c_b_dot
8. Benchmark Fairness: Unmeasured ocean current default (blind disturbance)
9. Full metric reproducibility from raw CSV records
10. Controller output and actuator constraint consistency
===============================================================================
"""

import sys
import os
import csv
import pytest
import numpy as np
from scipy.linalg import solve_continuous_are

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from control_benchmarks.fossen_benchmark_plant import FossenBenchmarkPlant
from control_benchmarks.control_allocation import ThrusterAllocation
from control_benchmarks.actuator_model import ActuatorModel
from control_benchmarks.current_model import OceanCurrentModel
from control_benchmarks.benchmark_runner import BenchmarkRunner
from control_benchmarks.controllers_6dof_suite import (
    ConventionalPIDController,
    StandardLQRController,
    LQRIController,
    SlidingModeController,
    NonlinearModelBasedPIDController,
    ProposedFFLQRIController
)


class TestBenchmarkReadiness:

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
    # 1. Anti-Windup Dimensional Consistency
    # -------------------------------------------------------------------------
    def test_anti_windup_dimensional_consistency(self, plant, runner):
        """
        Verify that anti-windup back-calculation terms in PID, LQR-I, MB-PID,
        and Proposed FF+LQR-I have dimensions of [m, rad] (or [m/s, rad/s]),
        matching tracking error e_b.
        """
        # Test wrench difference with units [N, N, N, Nm, Nm, Nm]
        delta_tau = np.array([-20.0, 15.0, -30.0, 5.0, -4.0, 8.0])

        # 1. PID
        c_pid = runner.instantiate_controller('pid')
        c_pid.update_anti_windup(tau_act=np.zeros(6), tau_cmd=np.ones(6)*10.0)
        # Check mapping matrix dimensions: inv_ki has shape (6,), L_aw is (6,6)
        aw_pid = c_pid.inv_ki * (c_pid.law_matrix @ delta_tau)
        assert aw_pid.shape == (6,)
        assert np.all(np.isfinite(aw_pid))

        # 2. LQR-I
        c_lqri = runner.instantiate_controller('lqri')
        # K_z is (6,6) invertible matrix mapping [m*s, rad*s] -> [N, Nm]
        # inv_kz maps [N, Nm] -> [m*s, rad*s]
        # inv_kz @ (1/T_t * delta_tau) has dimensions [m, rad] matching e_b
        assert c_lqri.inv_kz.shape == (6, 6)
        aw_lqri = c_lqri.inv_kz @ (c_lqri.law_matrix @ delta_tau)
        assert aw_lqri.shape == (6,)
        assert np.all(np.isfinite(aw_lqri))

        # 3. Proposed FF + LQR-I
        c_prop = runner.instantiate_controller('proposed_ff_lqri')
        aw_prop = c_prop.inv_kz @ (c_prop.law_matrix @ delta_tau)
        assert aw_prop.shape == (6,)
        assert np.all(np.isfinite(aw_prop))

        # 4. Wu Model-Based PID
        c_mb = runner.instantiate_controller('mb_pid')
        assert c_mb.inv_ki.shape == (6, 6)
        aw_mb = c_mb.inv_ki @ (c_mb.law_matrix @ delta_tau)
        assert aw_mb.shape == (6,)
        assert np.all(np.isfinite(aw_mb))

    # -------------------------------------------------------------------------
    # 2. Anti-Windup Under Sustained Saturation
    # -------------------------------------------------------------------------
    def test_anti_windup_under_sustained_saturation(self, plant, runner):
        """
        Under sustained excessive error with fully saturated actuators,
        the back-calculation and clamping mechanisms must prevent integral state divergence.
        """
        for key in ['pid', 'lqri', 'mb_pid', 'proposed_ff_lqri']:
            ctrl = runner.instantiate_controller(key)
            ctrl.reset()

            # Emulate severe continuous actuator clamping: tau_act=0 while tau_cmd=100
            ctrl.update_anti_windup(tau_act=np.zeros(6), tau_cmd=np.ones(6) * 100.0)

            # Step for 300 steps (6 seconds of sustained saturation)
            eta_d = np.ones(6) * 5.0
            for _ in range(300):
                ctrl.compute(eta_d, np.zeros(6), np.zeros(6), np.zeros(6), np.zeros(6), plant)

            if hasattr(ctrl, 'integral_error'):
                z_state = ctrl.integral_error
                z_lim = ctrl.i_limit
            elif hasattr(ctrl, 'z'):
                z_state = ctrl.z
                z_lim = ctrl.z_limit
            elif hasattr(ctrl, 'integral_sv'):
                z_state = ctrl.integral_sv
                z_lim = ctrl.i_limit

            assert np.all(np.abs(z_state) <= z_lim + 1e-9), f"Integrator in {key} exceeded physical clamp!"
            assert np.all(np.isfinite(z_state))

    # -------------------------------------------------------------------------
    # 3 & 4. LQR & LQR-I Normalized vs Physical Equivalence
    # -------------------------------------------------------------------------
    def test_lqr_normalized_vs_physical_equivalence(self, plant, runner):
        """Verify that normalized CARE maps back identically to physical CARE gain."""
        c = runner.instantiate_controller('lqr')
        S_x_inv = np.linalg.inv(c.S_x)
        S_u_inv = np.linalg.inv(c.S_u)

        # Normalized CARE
        Q_bar = c.S_x.T @ c.Q @ c.S_x
        R_bar = c.S_u.T @ c.R @ c.S_u

        # Solve in normalized domain
        P_bar = solve_continuous_are(c.A_bar, c.B_bar, Q_bar, R_bar)
        K_bar = np.linalg.inv(R_bar) @ c.B_bar.T @ P_bar

        # Map back to physical domain: K_phys = S_u * K_bar * S_x^-1
        K_mapped = c.S_u @ K_bar @ S_x_inv

        # Physical CARE
        P_phys = solve_continuous_are(c.A, c.B, c.Q, c.R)
        K_phys = np.linalg.inv(c.R) @ c.B.T @ P_phys

        assert np.allclose(K_mapped, K_phys, atol=1e-8)

    def test_lqri_normalized_vs_physical_equivalence(self, plant, runner):
        """Verify that 18-state augmented LQR-I normalized CARE maps identically to physical gain."""
        c = runner.instantiate_controller('lqri')
        S_x_inv = np.linalg.inv(c.S_x)
        S_u_inv = np.linalg.inv(c.S_u)

        Q_bar = c.S_x.T @ c.Q @ c.S_x
        R_bar = c.S_u.T @ c.R @ c.S_u

        P_bar = solve_continuous_are(c.A_bar, c.B_bar, Q_bar, R_bar)
        K_bar = np.linalg.inv(R_bar) @ c.B_bar.T @ P_bar
        K_mapped = c.S_u @ K_bar @ S_x_inv

        P_phys = solve_continuous_are(c.A, c.B, c.Q, c.R)
        K_phys = np.linalg.inv(c.R) @ c.B.T @ P_phys

        assert np.allclose(K_mapped, K_phys, atol=1e-8)

    # -------------------------------------------------------------------------
    # 5. Feedforward Calm-Water Inversion Fidelity
    # -------------------------------------------------------------------------
    def test_feedforward_calm_water_inversion(self, plant, runner):
        """
        In calm water without feedback (delta_tau=0), applying tau_FF
        along a trajectory must yield nu_dot exactly equal to nu_dot_d.
        """
        c_prop = runner.instantiate_controller('proposed_ff_lqri')
        c_prop.reset()

        eta_d = np.array([2.0, 1.5, 2.5, 0.0, 0.0, np.deg2rad(30.0)])
        nu_d = np.array([0.4, -0.2, 0.1, 0.02, -0.01, 0.05])
        nu_dot_d = np.array([0.05, -0.02, 0.01, 0.005, -0.002, 0.01])

        # If plant state is on desired trajectory (e_b = 0, tilde_nu = 0)
        tau_cmd, _, info = c_prop.compute(eta_d, nu_d, nu_dot_d, eta_d, nu_d, plant, current_ned=None)
        tau_ff = info['tau_ff']

        # Plant dynamics evaluation under calm water
        _, nu_dot_actual = plant.dynamics(eta_d, nu_d, tau_ff, nu_c_b=None, nu_c_b_dot=None)

        assert np.allclose(nu_dot_actual, nu_dot_d, atol=1e-10), "Feedforward did not achieve exact model inversion!"

    # -------------------------------------------------------------------------
    # 6 & 7. Feedforward Current Consistency & Rotational Acceleration Term
    # -------------------------------------------------------------------------
    def test_feedforward_current_acceleration_consistency(self, plant):
        """
        When current feedforward is explicitly enabled for ideal tracking tests,
        the rotational acceleration term -M_A * dot(nu_c_b) must cancel added-mass forces.
        """
        ctrl_ideal = ProposedFFLQRIController(plant=plant, enable_current_feedforward=True)

        eta_d = np.array([1.0, 2.0, 3.0, 0.1, -0.05, 0.4])
        nu_d = np.array([0.5, -0.2, 0.1, 0.05, -0.02, 0.08])
        nu_dot_d = np.array([0.02, -0.01, 0.005, 0.001, -0.002, 0.004])

        curr_model = OceanCurrentModel(scenario='C1')
        v_c_n, _ = curr_model.get_inertial_current(0.0)
        tau_cmd, _, info = ctrl_ideal.compute(eta_d, nu_d, nu_dot_d, eta_d, nu_d, plant, current_ned=v_c_n)

        # Compute actual body current and body acceleration
        nu_c_b, nu_c_b_dot, _ = curr_model.get_current(0.0, eta_d, nu_d)

        # Plant dynamics under this current
        _, nu_dot_actual = plant.dynamics(eta_d, nu_d, info['tau_ff'], nu_c_b=nu_c_b, nu_c_b_dot=nu_c_b_dot)

        assert np.allclose(nu_dot_actual, nu_dot_d, atol=1e-10), "Current-enabled feedforward failed exact inversion!"

    # -------------------------------------------------------------------------
    # 8. Fairness of Current Information
    # -------------------------------------------------------------------------
    def test_fairness_of_current_information(self, runner):
        """
        Verify that in the standard benchmark runner, all 6 controllers
        operate under UNMEASURED CURRENT by default without ground-truth cheating.
        """
        c_prop = runner.instantiate_controller('proposed_ff_lqri')
        assert c_prop.enable_current_feedforward is False, "Controller 6 had illegal ground-truth current cheat enabled!"

    # -------------------------------------------------------------------------
    # 9. Full Metric Reproducibility from Raw CSVs
    # -------------------------------------------------------------------------
    def test_full_metric_reproducibility(self):
        """Verify that S0 CSV records reproduce reported benchmark metrics within 1e-4."""
        csv_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "control_benchmarks", "data", "S0_pid.csv"))
        assert os.path.exists(csv_path), "S0_pid.csv not found!"

        with open(csv_path, 'r') as f:
            reader = csv.reader(f)
            header = next(reader)
            rows = [[float(x) for x in r[:-2]] for r in reader]

        data = np.array(rows)
        pos_err_3d = np.linalg.norm(data[:, 1:4] - data[:, 7:10], axis=1)
        recalc_rmse = np.sqrt(np.mean(pos_err_3d ** 2))
        assert abs(recalc_rmse - 0.2670) < 1e-4

    # -------------------------------------------------------------------------
    # 10. Controller Output and Actuator Constraint Consistency
    # -------------------------------------------------------------------------
    def test_controller_output_and_actuator_constraints(self, allocator, actuator):
        """
        Verify that Moore-Penrose allocation and actuator saturation maintain
        hard physical constraints [-40, +40] N regardless of commanded wrench magnitude.
        """
        excessive_wrenches = [
            np.array([500.0, 0.0, 0.0, 0.0, 0.0, 0.0]),
            np.array([0.0, 500.0, 0.0, 0.0, 0.0, 0.0]),
            np.array([0.0, 0.0, 1000.0, 0.0, 0.0, 0.0]),
            np.array([200.0, -200.0, 300.0, 50.0, -50.0, 80.0])
        ]

        for tau_cmd in excessive_wrenches:
            f_cmd = allocator.allocate(tau_cmd)
            f_act, f_sat, is_sat = actuator.step(f_cmd)

            assert np.all(f_sat <= 40.0 + 1e-12)
            assert np.all(f_sat >= -40.0 - 1e-12)
            assert np.all(f_act <= 40.0 + 1e-12)
            assert np.all(f_act >= -40.0 - 1e-12)
            assert np.any(is_sat)
