#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
TEST SUITE: FINAL MATHEMATICAL GATE BEFORE S1-S9 EXPERIMENTS
===============================================================================
Prompt 2C Regression & Mathematical Verification Gate:
1. test_lqri_zero_attitude_kinematics
2. test_lqri_nonzero_yaw_kinematics
3. test_lqri_nonzero_roll_pitch_kinematics
4. test_antiwindup_positive_saturation
5. test_antiwindup_negative_saturation
6. test_mimo_antiwindup_cross_coupling
7. test_command_saturation_ratio
8. test_actual_actuator_saturation
9. test_constrained_wrench_capability
10. test_feedforward_frame_consistency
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
from control_benchmarks.current_model import OceanCurrentModel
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


class TestFinalMathematicalGate:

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
    # Helper to build LQR-I local linearization at arbitrary attitude eta_0
    # -------------------------------------------------------------------------
    def _build_lqri_linearization(self, plant, eta_0):
        M_inv = plant.M_inv
        D_L = np.diag(plant.D_L_diag)
        G_hover = plant.G_rot_hover
        J_0 = plant.kinematics_jacobian(eta_0)

        A_aug = np.zeros((18, 18), dtype=float)
        A_aug[0:6, 12:18] = J_0
        A_aug[6:12, 0:6] = np.eye(6)
        A_aug[12:18, 0:6] = -M_inv @ G_hover
        A_aug[12:18, 12:18] = -M_inv @ D_L

        B_aug = np.zeros((18, 6), dtype=float)
        B_aug[12:18, 0:6] = -M_inv  # Canonical: dot(tilde_nu) = ... - M^-1 * delta_tau

        q_diag = [100.0, 100.0, 180.0, 30.0, 30.0, 60.0,
                  40.0,  40.0,  80.0,  10.0, 10.0, 20.0,
                  15.0,  15.0,  25.0,  5.0,  5.0,  10.0]
        r_diag = [1.0, 1.0, 1.0, 1.0, 1.0, 1.0]
        Q = np.diag(q_diag)
        R = np.diag(r_diag)

        return A_aug, B_aug, Q, R, J_0

    # -------------------------------------------------------------------------
    # 1. test_lqri_zero_attitude_kinematics
    # -------------------------------------------------------------------------
    def test_lqri_zero_attitude_kinematics(self, plant):
        """
        Verify LQR-I linearization at zero attitude (phi=0, theta=0, psi=0).
        J(0) = I_6, Controllability rank = 18/18, CARE residual < 1e-10, stable.
        """
        eta_0 = np.zeros(6)
        A, B, Q, R, J_0 = self._build_lqri_linearization(plant, eta_0)

        assert np.allclose(J_0, np.eye(6), atol=1e-12), "J(0) must equal identity I_6"

        # Controllability rank
        M_ctrb = [B]
        cur = B
        for _ in range(17):
            cur = A @ cur
            M_ctrb.append(cur)
        ctrb_mat = np.hstack(M_ctrb)
        rank = np.linalg.matrix_rank(ctrb_mat)
        assert rank == 18, f"Controllability rank was {rank}, expected 18"

        # Solve CARE
        P = solve_continuous_are(A, B, Q, R)
        care_res = np.linalg.norm(A.T @ P + P @ A - P @ B @ np.linalg.inv(R) @ B.T @ P + Q)
        assert care_res < 1e-10, f"CARE residual {care_res} exceeds 1e-10"

        # Closed-loop stability
        K = np.linalg.inv(R) @ B.T @ P
        A_cl = A - B @ K
        eigs = np.linalg.eigvals(A_cl)
        assert np.all(np.real(eigs) < -0.1), f"Unstable or slow eigenvalues: {eigs}"

    # -------------------------------------------------------------------------
    # 2. test_lqri_nonzero_yaw_kinematics
    # -------------------------------------------------------------------------
    def test_lqri_nonzero_yaw_kinematics(self, plant):
        """
        Verify LQR-I linearization at nonzero yaw (phi=0, theta=0, psi=45 deg).
        J(eta_0) != I_6, Controllability rank = 18/18, CARE residual < 1e-10, stable.
        """
        eta_0 = np.array([0.0, 0.0, 0.0, 0.0, 0.0, np.deg2rad(45.0)])
        A, B, Q, R, J_0 = self._build_lqri_linearization(plant, eta_0)

        assert not np.allclose(J_0, np.eye(6)), "J(eta_0) must NOT equal identity at yaw=45 deg"

        # Controllability rank
        M_ctrb = [B]
        cur = B
        for _ in range(17):
            cur = A @ cur
            M_ctrb.append(cur)
        ctrb_mat = np.hstack(M_ctrb)
        rank = np.linalg.matrix_rank(ctrb_mat)
        assert rank == 18, f"Controllability rank was {rank}, expected 18"

        # Solve CARE
        P = solve_continuous_are(A, B, Q, R)
        care_res = np.linalg.norm(A.T @ P + P @ A - P @ B @ np.linalg.inv(R) @ B.T @ P + Q)
        assert care_res < 1e-10, f"CARE residual {care_res} exceeds 1e-10"

        # Closed-loop stability
        K = np.linalg.inv(R) @ B.T @ P
        A_cl = A - B @ K
        eigs = np.linalg.eigvals(A_cl)
        assert np.all(np.real(eigs) < -0.1), f"Unstable closed-loop eigenvalues: {eigs}"

    # -------------------------------------------------------------------------
    # 3. test_lqri_nonzero_roll_pitch_kinematics
    # -------------------------------------------------------------------------
    def test_lqri_nonzero_roll_pitch_kinematics(self, plant):
        """
        Verify LQR-I linearization at nonzero attitude (phi=10 deg, theta=5 deg, psi=45 deg).
        J(eta_0) != I_6, Controllability rank = 18/18, CARE residual < 1e-10, stable.
        """
        eta_0 = np.array([0.0, 0.0, 0.0, np.deg2rad(10.0), np.deg2rad(5.0), np.deg2rad(45.0)])
        A, B, Q, R, J_0 = self._build_lqri_linearization(plant, eta_0)

        assert not np.allclose(J_0, np.eye(6)), "J(eta_0) must NOT equal identity at non-zero RPY"

        # Controllability rank
        M_ctrb = [B]
        cur = B
        for _ in range(17):
            cur = A @ cur
            M_ctrb.append(cur)
        ctrb_mat = np.hstack(M_ctrb)
        rank = np.linalg.matrix_rank(ctrb_mat)
        assert rank == 18, f"Controllability rank was {rank}, expected 18"

        # Solve CARE
        P = solve_continuous_are(A, B, Q, R)
        care_res = np.linalg.norm(A.T @ P + P @ A - P @ B @ np.linalg.inv(R) @ B.T @ P + Q)
        assert care_res < 1e-10, f"CARE residual {care_res} exceeds 1e-10"

        # Closed-loop stability
        K = np.linalg.inv(R) @ B.T @ P
        A_cl = A - B @ K
        eigs = np.linalg.eigvals(A_cl)
        assert np.all(np.real(eigs) < -0.1), f"Unstable closed-loop eigenvalues: {eigs}"

    # -------------------------------------------------------------------------
    # 4. test_antiwindup_positive_saturation
    # -------------------------------------------------------------------------
    def test_antiwindup_positive_saturation(self, plant, runner, allocator, actuator):
        """
        Verify anti-windup clamping and recovery under sustained positive step.
        When actuators are saturated, integral state remains bounded and returns smoothly.
        """
        ctrl = runner.instantiate_controller('lqri')
        ctrl.reset()

        # Step towards +10m in Surge (causes hard positive saturation)
        eta_d = np.array([10.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        eta = np.zeros(6)
        nu = np.zeros(6)

        # Apply for 50 steps: actuators saturate
        for _ in range(50):
            tau_cmd, _, _ = ctrl.compute(eta_d, np.zeros(6), np.zeros(6), eta, nu, plant)
            f_cmd = allocator.allocate(tau_cmd)
            f_act, _, _ = actuator.step(f_cmd)
            tau_act = allocator.reconstruct_wrench(f_act)
            ctrl.update_anti_windup(tau_act, tau_cmd)

        assert abs(ctrl.z[0]) <= ctrl.z_limit[0] + 1e-9, "Integrator exceeded z_limit!"

        # Now simulate recovery by setting position to reference
        eta = eta_d.copy()
        for _ in range(50):
            tau_cmd, _, _ = ctrl.compute(eta_d, np.zeros(6), np.zeros(6), eta, nu, plant)
            f_cmd = allocator.allocate(tau_cmd)
            f_act, _, _ = actuator.step(f_cmd)
            tau_act = allocator.reconstruct_wrench(f_act)
            ctrl.update_anti_windup(tau_act, tau_cmd)

        # Anti-windup should have prevented unbounded accumulation
        assert abs(ctrl.z[0]) < ctrl.z_limit[0], "Integrator failed to recover towards zero!"

    # -------------------------------------------------------------------------
    # 5. test_antiwindup_negative_saturation
    # -------------------------------------------------------------------------
    def test_antiwindup_negative_saturation(self, plant, runner, allocator, actuator):
        """
        Verify anti-windup clamping and recovery under sustained negative step.
        """
        ctrl = runner.instantiate_controller('lqri')
        ctrl.reset()

        eta_d = np.array([-10.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        eta = np.zeros(6)
        nu = np.zeros(6)

        for _ in range(50):
            tau_cmd, _, _ = ctrl.compute(eta_d, np.zeros(6), np.zeros(6), eta, nu, plant)
            f_cmd = allocator.allocate(tau_cmd)
            f_act, _, _ = actuator.step(f_cmd)
            tau_act = allocator.reconstruct_wrench(f_act)
            ctrl.update_anti_windup(tau_act, tau_cmd)

        assert abs(ctrl.z[0]) <= ctrl.z_limit[0] + 1e-9, "Integrator exceeded negative z_limit!"

        # Recovery
        eta = eta_d.copy()
        for _ in range(50):
            tau_cmd, _, _ = ctrl.compute(eta_d, np.zeros(6), np.zeros(6), eta, nu, plant)
            f_cmd = allocator.allocate(tau_cmd)
            f_act, _, _ = actuator.step(f_cmd)
            tau_act = allocator.reconstruct_wrench(f_act)
            ctrl.update_anti_windup(tau_act, tau_cmd)

        assert abs(ctrl.z[0]) < ctrl.z_limit[0], "Integrator failed to recover towards zero!"

    # -------------------------------------------------------------------------
    # 6. test_mimo_antiwindup_cross_coupling
    # -------------------------------------------------------------------------
    def test_mimo_antiwindup_cross_coupling(self, plant, runner, allocator, actuator):
        """
        Verify that saturating surge does NOT cause divergence in other unsaturated axes.
        K_z condition number is well-conditioned (< 10).
        """
        ctrl = runner.instantiate_controller('lqri')
        ctrl.reset()

        assert np.linalg.cond(ctrl.K_I) < 10.0, f"K_I matrix ill-conditioned: cond={np.linalg.cond(ctrl.K_I)}"

        # Commanded error purely in Surge: [5.0, 0, 0, 0, 0, 0]
        eta_d = np.array([5.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        eta = np.zeros(6)
        nu = np.zeros(6)

        for _ in range(100):
            tau_cmd, _, _ = ctrl.compute(eta_d, np.zeros(6), np.zeros(6), eta, nu, plant)
            f_cmd = allocator.allocate(tau_cmd)
            f_act, _, _ = actuator.step(f_cmd)
            tau_act = allocator.reconstruct_wrench(f_act)
            ctrl.update_anti_windup(tau_act, tau_cmd)

        # Surge integrator is active, but non-excited axes must remain bounded and negligible
        assert abs(ctrl.z[0]) > 0.1, "Surge integrator should be accumulating"
        # Perfectly uncoupled lateral DOFs remain machine-zero
        assert abs(ctrl.z[1]) < 1e-4, f"Sway integrator cross-coupled divergence: {ctrl.z[1]}"
        assert abs(ctrl.z[3]) < 1e-4, f"Roll integrator cross-coupled divergence: {ctrl.z[3]}"
        assert abs(ctrl.z[5]) < 1e-4, f"Yaw integrator cross-coupled divergence: {ctrl.z[5]}"
        # Coupled longitudinal/vertical DOFs (heave trim lag, pitch moment) remain well-bounded
        assert abs(ctrl.z[2]) < 0.1, f"Heave integrator exceeded bound: {ctrl.z[2]}"
        assert abs(ctrl.z[4]) < 1.0, f"Pitch integrator exceeded bound: {ctrl.z[4]}"
        assert np.all(np.abs(ctrl.z) <= ctrl.z_limit), "Integrator state exceeded hard z_limit!"

    # -------------------------------------------------------------------------
    # 7. test_command_saturation_ratio
    # -------------------------------------------------------------------------
    def test_command_saturation_ratio(self, allocator, actuator):
        """
        Verify that metric command_saturation_ratio accurately calculates
        raw command clipping to [-40, 40] N even before actuator lag reaches saturation.
        """
        # Command an excessive wrench demanding f_cmd > 40 N
        tau_cmd = np.array([300.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        f_cmd = allocator.allocate(tau_cmd)

        # Single step with lag: f_act will only move slightly towards 40 N,
        # but f_cmd is heavily clipped!
        actuator.reset()
        f_act, f_sat, is_sat = actuator.step(f_cmd)

        time_arr = np.array([0.0, 0.02])
        thruster_forces = np.vstack([np.zeros(8), f_act])
        f_cmd_forces = np.vstack([f_cmd, f_cmd])

        metrics = BenchmarkMetrics.compute_actuator_metrics(
            time_arr=time_arr,
            thruster_forces=thruster_forces,
            f_cmd_forces=f_cmd_forces
        )

        assert metrics['command_saturation_ratio'] > 0.0, "Command saturation ratio failed to detect clipping!"
        assert metrics['command_saturation_ratio'] >= metrics['actuator_saturation_ratio']

    # -------------------------------------------------------------------------
    # 8. test_actual_actuator_saturation
    # -------------------------------------------------------------------------
    def test_actual_actuator_saturation(self, allocator, actuator):
        """
        Verify that metric actual_actuator_saturation reflects physical actuator state
        and actuator_tracking_error_rms (e_f) is computed properly.
        """
        actuator.reset()
        f_cmd = np.ones(8) * 40.0

        # Step until actuator reaches steady-state 40 N
        for _ in range(50):
            f_act, _, _ = actuator.step(f_cmd)

        time_arr = np.linspace(0.0, 1.0, 50)
        thruster_forces = np.tile(f_act, (50, 1))
        f_cmd_forces = np.tile(f_cmd, (50, 1))

        metrics = BenchmarkMetrics.compute_actuator_metrics(
            time_arr=time_arr,
            thruster_forces=thruster_forces,
            f_cmd_forces=f_cmd_forces
        )

        assert abs(metrics['actuator_saturation_ratio'] - 1.0) < 1e-4, "Actuator should be fully saturated!"
        assert metrics['actuator_tracking_error_rms'] < 1e-3, "e_f should be near zero at steady-state!"

    # -------------------------------------------------------------------------
    # 9. test_constrained_wrench_capability
    # -------------------------------------------------------------------------
    def test_constrained_wrench_capability(self, allocator):
        """
        Verify zonotope thrust capacity bounds:
        Single axis maximums vs simultaneous multi-axis capability.
        Simultaneous maximum Surge + Sway violates 40 N limit by factor of ~2.
        """
        T = allocator.T
        max_surge = np.sum(np.abs(T[0, :])) * 40.0
        max_sway = np.sum(np.abs(T[1, :])) * 40.0
        max_heave = np.sum(np.abs(T[2, :])) * 40.0

        assert abs(max_surge - 113.12) < 0.1
        assert abs(max_sway - 113.12) < 0.1
        assert abs(max_heave - 160.00) < 0.1

        # Simultaneous maximum demand in Surge AND Sway
        tau_simultaneous = np.array([max_surge, max_sway, 0.0, 0.0, 0.0, 0.0])
        f_req = allocator.allocate(tau_simultaneous)

        # Thrusters 2 and 3 must exceed 40 N
        assert np.max(np.abs(f_req)) > 75.0, f"Max thrust {np.max(np.abs(f_req))} did not show coupling!"
        assert np.max(np.abs(f_req)) / 40.0 > 1.9, "Simultaneous demand must require ~2x single-axis limit!"

    # -------------------------------------------------------------------------
    # 10. test_feedforward_frame_consistency
    # -------------------------------------------------------------------------
    def test_feedforward_frame_consistency(self, plant, runner):
        """
        Verify frame consistency across 3 conditions:
        1. Calm water: tau_ff yields nu_dot_actual == nu_dot_d.
        2. Blind disturbance: default enable_current_feedforward=False.
        3. Ideal known current: rotational body acceleration term cancels added-mass force.
        """
        eta_d = np.array([1.5, -2.0, 3.0, 0.1, -0.05, 0.3])
        nu_d = np.array([0.4, -0.2, 0.1, 0.02, -0.01, 0.05])
        nu_dot_d = np.array([0.02, -0.01, 0.005, 0.001, -0.002, 0.004])

        # 1. Calm water exact inversion
        ctrl_blind = runner.instantiate_controller('proposed_ff_lqri')
        assert ctrl_blind.enable_current_feedforward is False, "Blind disturbance fairness violated!"

        tau_cmd, _, info = ctrl_blind.compute(eta_d, nu_d, nu_dot_d, eta_d, nu_d, plant, current_ned=None)
        _, nu_dot_calm = plant.dynamics(eta_d, nu_d, info['tau_ff'], nu_c_b=None, nu_c_b_dot=None)
        assert np.allclose(nu_dot_calm, nu_dot_d, atol=1e-10), "Calm water inversion failed!"

        # 2. Ideal known current inversion with body rotational acceleration
        ctrl_ideal = ProposedFFLQRIController(plant=plant, enable_current_feedforward=True)
        curr_model = OceanCurrentModel(scenario='C1')
        v_c_n, _ = curr_model.get_inertial_current(0.0)
        tau_cmd_id, _, info_id = ctrl_ideal.compute(eta_d, nu_d, nu_dot_d, eta_d, nu_d, plant, current_ned=v_c_n)

        nu_c_b, nu_c_b_dot, _ = curr_model.get_current(0.0, eta_d, nu_d)
        _, nu_dot_curr = plant.dynamics(eta_d, nu_d, info_id['tau_ff'], nu_c_b=nu_c_b, nu_c_b_dot=nu_c_b_dot)
        assert np.allclose(nu_dot_curr, nu_dot_d, atol=1e-10), "Ideal current feedforward inversion failed!"
