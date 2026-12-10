#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
TEST SUITE: THRUSTER ALLOCATION & ACTUATOR SATURATION
===============================================================================
Verifies:
1. Matrix dimensions (6 x 8)
2. Matrix rank (6, full row rank)
3. Singular values and condition numbers (raw, scaled by length, equilibrated)
4. Unconstrained reconstruction error ||T*f - tau_cmd|| < 1e-12
5. Constrained reconstruction under [-40, +40] N saturation
6. Actuator model 1st-order lag and saturation clamping
===============================================================================
"""

import sys
import os
import pytest
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from control_benchmarks.control_allocation import ThrusterAllocation
from control_benchmarks.actuator_model import ActuatorModel


class TestThrusterAllocation:

    @pytest.fixture
    def allocator(self):
        return ThrusterAllocation(f_min=-40.0, f_max=40.0)

    @pytest.fixture
    def actuator(self):
        return ActuatorModel(f_min=-40.0, f_max=40.0, tau_m=0.05, dt=0.02)

    def test_dimensions_and_rank(self, allocator):
        """Allocation matrix T must be 6x8 and rank 6."""
        assert allocator.T.shape == (6, 8)
        assert allocator.rank == 6
        assert len(allocator.singular_values) == 6
        assert np.all(allocator.singular_values > 0.0)

    def test_condition_numbers(self, allocator):
        """Verify singular values, raw condition number, and scaled condition numbers."""
        sv = allocator.singular_values
        raw_cond = allocator.raw_condition_number
        assert np.isclose(raw_cond, sv[0] / sv[-1], atol=1e-3)
        assert raw_cond > 1.0

        # Scaled condition number by characteristic length
        assert allocator.scaled_condition_number > 0.0
        assert allocator.equilibrated_condition_number > 0.0

    def test_unconstrained_reconstruction(self, allocator):
        """
        In the unconstrained linear regime, Moore-Penrose pseudo-inverse must achieve
        perfect reconstruction: ||T * pinv(T) * tau_cmd - tau_cmd|| == 0.
        """
        test_wrenches = [
            np.array([10.0, 0.0, 0.0, 0.0, 0.0, 0.0]),
            np.array([0.0, 10.0, 0.0, 0.0, 0.0, 0.0]),
            np.array([0.0, 0.0, 10.0, 0.0, 0.0, 0.0]),
            np.array([0.0, 0.0, 0.0, 2.0, 0.0, 0.0]),
            np.array([0.0, 0.0, 0.0, 0.0, 2.0, 0.0]),
            np.array([0.0, 0.0, 0.0, 0.0, 0.0, 2.0]),
            np.array([15.0, -8.0, 12.0, 1.5, -0.8, 3.2])
        ]

        for tau_cmd in test_wrenches:
            f_cmd = allocator.allocate(tau_cmd)
            tau_rec, err = allocator.evaluate_reconstruction(tau_cmd, f_cmd)
            assert np.allclose(tau_rec, tau_cmd, atol=1e-12)
            assert err < 1e-12

    def test_saturation_clamping(self, allocator, actuator):
        """
        When commanded wrench exceeds thruster limits (e.g. 500 N),
        actuator must clamp thruster forces to [-40, 40] N.
        """
        tau_excessive = np.array([500.0, 500.0, 500.0, 50.0, 50.0, 50.0])
        f_cmd = allocator.allocate(tau_excessive)

        f_act, f_sat, is_sat = actuator.step(f_cmd)

        assert np.all(f_sat <= 40.0 + 1e-9)
        assert np.all(f_sat >= -40.0 - 1e-9)
        assert np.any(is_sat)

        # Reconstructed wrench after saturation will deviate from unconstrained command
        tau_rec, recon_err = allocator.evaluate_reconstruction(tau_excessive, f_sat)
        assert recon_err > 0.0

    def test_actuator_dynamics_lag(self, actuator):
        """
        Actuator with tau_m = 0.05 s must respond smoothly (lagged),
        not jumping to full command instantaneously.
        """
        actuator.reset()
        step_cmd = np.ones(8) * 30.0

        f_act_1, _, _ = actuator.step(step_cmd)
        # In one step (dt=0.02, tau_m=0.05), alpha = 0.02 / 0.07 = 0.2857
        # f_act_1 should be ~ 30 * 0.2857 = 8.57 N
        assert 5.0 < f_act_1[0] < 15.0

        # After many steps, should converge to 30.0 N
        for _ in range(50):
            f_act, _, _ = actuator.step(step_cmd)

        assert np.allclose(f_act, 30.0, atol=1e-2)
