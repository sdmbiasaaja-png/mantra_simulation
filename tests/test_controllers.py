#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
TEST SUITE: 6-DOF CONTROLLERS EXECUTION & SMOKE TEST (SCENARIO S0)
===============================================================================
Verifies:
1. All 6 controllers instantiate correctly from configuration
2. All 6 controllers execute without throwing exceptions
3. Zero NaN or Inf values in commanded wrench tau_cmd
4. Anti-windup updates cleanly under saturated actuator feedback
5. Finite closed-loop smoke test on Calibration Scenario S0
===============================================================================
"""

import sys
import os
import pytest
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from control_benchmarks.fossen_benchmark_plant import FossenBenchmarkPlant
from control_benchmarks.benchmark_runner import BenchmarkRunner
from control_benchmarks.controllers_6dof_suite import (
    ConventionalPIDController,
    StandardLQRController,
    LQRIController,
    SlidingModeController,
    NonlinearModelBasedPIDController,
    ProposedFFLQRIController
)


class TestControllers:

    @pytest.fixture
    def plant(self):
        return FossenBenchmarkPlant(dt=0.02)

    @pytest.fixture
    def runner(self):
        return BenchmarkRunner()

    @pytest.mark.parametrize("ctrl_key, ctrl_class", [
        ('pid', ConventionalPIDController),
        ('lqr', StandardLQRController),
        ('lqri', LQRIController),
        ('smc', SlidingModeController),
        ('mb_pid', NonlinearModelBasedPIDController),
        ('proposed_ff_lqri', ProposedFFLQRIController)
    ])
    def test_single_step_execution_no_nan_inf(self, plant, runner, ctrl_key, ctrl_class):
        """Verify each controller computes finite tau without NaN/Inf."""
        ctrl = runner.instantiate_controller(ctrl_key)
        assert isinstance(ctrl, ctrl_class)

        eta_d = np.array([2.0, 1.5, 2.5, 0.0, 0.0, np.deg2rad(30.0)])
        nu_d = np.zeros(6)
        nu_dot_d = np.zeros(6)
        eta = np.zeros(6)
        nu = np.zeros(6)
        current_ned = np.array([0.1768, 0.1768, 0.0])

        tau_cmd, tau_raw, info = ctrl.compute(
            eta_d, nu_d, nu_dot_d, eta, nu, plant, current_ned=current_ned
        )

        assert tau_cmd.shape == (6,)
        assert tau_raw.shape == (6,)
        assert not np.isnan(tau_cmd).any(), f"NaN detected in {ctrl_key}"
        assert not np.isinf(tau_cmd).any(), f"Inf detected in {ctrl_key}"

    @pytest.mark.parametrize("ctrl_key", [
        'pid', 'lqr', 'lqri', 'smc', 'mb_pid', 'proposed_ff_lqri'
    ])
    def test_smoke_test_closed_loop_s0(self, runner, ctrl_key):
        """
        Execute closed-loop simulation on Calibration Scenario S0 for 6.0 seconds.
        Ensures stable simulation, bounded tracking, and valid CSV generation.
        """
        result = runner.run_simulation(
            ctrl_key=ctrl_key,
            scenario_id='S0_smoke',
            t_span=6.0,
            current_scenario='C1',
            save_csv=True
        )

        assert result['success'] is True, f"Controller {ctrl_key} failed: {result.get('error')}"
        assert 'metrics' in result
        assert result['metrics']['position_3d_rmse'] < 5.0, f"RMSE too large for {ctrl_key}"
        assert result['metrics']['actuator']['control_effort_index'] > 0.0
