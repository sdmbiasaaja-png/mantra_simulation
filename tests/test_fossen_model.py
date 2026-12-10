#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
TEST SUITE: FOSSEN MATHEMATICAL PLANT & HYDRODYNAMICS
===============================================================================
Verifies:
1. Calm-water hover equilibrium
2. Hover trim cancellation of net buoyancy (+2.0 N)
3. Hydrodynamic damping sign checks (+surge, +sway, +heave, +yaw)
4. Hydrostatic restoring moment sign checks (+roll, +pitch)
5. Current relative-velocity dynamics
6. RK4 numerical integration consistency
===============================================================================
"""

import sys
import os
import pytest
import numpy as np

# Ensure workspace root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from control_benchmarks.fossen_benchmark_plant import FossenBenchmarkPlant, wrap_to_pi


class TestFossenPlant:

    @pytest.fixture
    def plant(self):
        return FossenBenchmarkPlant(dt=0.02)

    def test_parameters_wu_2018(self, plant):
        """Verify parameters match Chu-Jou Wu (2018) Tables 5.1-5.3."""
        assert plant.m == 11.5
        assert plant.W == 112.8
        assert plant.B == 114.8
        assert np.allclose(plant.r_g, [0.0, 0.0, 0.02])
        assert np.allclose(plant.r_b, [0.0, 0.0, 0.0])
        assert plant.Ix == 0.16
        assert plant.Iy == 0.16
        assert plant.Iz == 0.16

        # Added mass
        assert plant.X_udot == -5.5
        assert plant.Y_vdot == -12.7
        assert plant.Z_wdot == -14.57
        assert plant.K_pdot == -0.12
        assert plant.M_qdot == -0.12
        assert plant.N_rdot == -0.12

        # Damping
        assert plant.Xu == -4.03
        assert plant.Yv == -6.22
        assert plant.Zw == -5.18
        assert plant.Xuu == -18.18
        assert plant.Yvv == -21.66
        assert plant.Zww == -36.99

    def test_calm_water_hover_equilibrium(self, plant):
        """
        At calm hover with trim wrench tau = [0, 0, 2.0, 0, 0, 0]^T:
        Acceleration nu_dot must be identically zero.
        """
        eta = np.zeros(6)
        nu = np.zeros(6)
        tau_trim = np.array([0.0, 0.0, 2.0, 0.0, 0.0, 0.0])

        eta_dot, nu_dot = plant.dynamics(eta, nu, tau_trim)

        assert np.allclose(eta_dot, 0.0, atol=1e-12)
        assert np.allclose(nu_dot, 0.0, atol=1e-12)

    def test_uncompensated_buoyancy_acceleration(self, plant):
        """
        At calm hover with tau = 0, vehicle has net positive buoyancy (+2.0 N upwards).
        In NED (z-down), this must produce negative vertical acceleration (w_dot < 0).
        """
        eta = np.zeros(6)
        nu = np.zeros(6)
        tau_zero = np.zeros(6)

        _, nu_dot = plant.dynamics(eta, nu, tau_zero)

        # Expected w_dot = -(W - B) / M_33 = -2.0 / (11.5 + 14.57) = -2.0 / 26.07
        expected_w_dot = -2.0 / (plant.m - plant.Z_wdot)
        assert nu_dot[2] < 0.0
        assert np.isclose(nu_dot[2], expected_w_dot, atol=1e-4)

    def test_hydrodynamic_damping_signs(self, plant):
        """
        Positive body velocity must encounter negative damping force opposing motion.
        """
        eta = np.zeros(6)
        tau_trim = np.array([0.0, 0.0, 2.0, 0.0, 0.0, 0.0])

        # 1. +surge (u > 0) -> u_dot must be negative
        nu_surge = np.array([0.5, 0.0, 0.0, 0.0, 0.0, 0.0])
        _, nu_dot = plant.dynamics(eta, nu_surge, tau_trim)
        assert nu_dot[0] < 0.0, "Positive surge velocity must produce negative deceleration"

        # 2. +sway (v > 0) -> v_dot must be negative
        nu_sway = np.array([0.0, 0.5, 0.0, 0.0, 0.0, 0.0])
        _, nu_dot = plant.dynamics(eta, nu_sway, tau_trim)
        assert nu_dot[1] < 0.0, "Positive sway velocity must produce negative deceleration"

        # 3. +heave (w > 0) -> heave deceleration
        nu_heave = np.array([0.0, 0.0, 0.5, 0.0, 0.0, 0.0])
        _, nu_dot = plant.dynamics(eta, nu_heave, tau_trim)
        assert nu_dot[2] < 0.0, "Positive heave velocity must produce negative deceleration"

        # 4. +yaw (r > 0) -> r_dot must be negative
        nu_yaw = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.5])
        _, nu_dot = plant.dynamics(eta, nu_yaw, tau_trim)
        assert nu_dot[5] < 0.0, "Positive yaw velocity must produce negative angular deceleration"

    def test_hydrostatic_restoring_moments_signs(self, plant):
        """
        Restoring forces g(eta) must oppose positive roll and positive pitch displacements.
        """
        nu = np.zeros(6)
        tau_trim = np.array([0.0, 0.0, 2.0, 0.0, 0.0, 0.0])

        # Positive roll (+10 deg): g[3] > 0, so in dynamics: tau - g(eta) produces negative roll acceleration
        eta_roll = np.array([0.0, 0.0, 0.0, np.deg2rad(10.0), 0.0, 0.0])
        g_roll = plant.restoring_forces(eta_roll)
        assert g_roll[3] > 0.0
        _, nu_dot = plant.dynamics(eta_roll, nu, tau_trim)
        assert nu_dot[3] < 0.0, "Positive roll must produce restoring negative angular acceleration"

        # Positive pitch (+10 deg): g[4] > 0, producing negative pitch acceleration
        eta_pitch = np.array([0.0, 0.0, 0.0, 0.0, np.deg2rad(10.0), 0.0])
        g_pitch = plant.restoring_forces(eta_pitch)
        assert g_pitch[4] > 0.0
        _, nu_dot = plant.dynamics(eta_pitch, nu, tau_trim)
        assert nu_dot[4] < 0.0, "Positive pitch must produce restoring negative angular acceleration"

    def test_current_relative_velocity(self, plant):
        """
        When vehicle moves at nu = nu_c_b, relative velocity nu_r is zero,
        hence hydrodynamic damping must be exactly zero.
        """
        eta = np.zeros(6)
        nu = np.array([0.25, 0.15, 0.0, 0.0, 0.0, 0.0])
        nu_c_b = nu.copy()
        tau_trim = np.array([0.0, 0.0, 2.0, 0.0, 0.0, 0.0])

        nu_r = plant.relative_velocity(nu, nu_c_b)
        assert np.allclose(nu_r, 0.0)

        d_nu_r = plant.damping(nu_r) @ nu_r
        assert np.allclose(d_nu_r, 0.0)

    def test_rk4_consistency(self, plant):
        """Verify RK4 integration step produces stable, finite, non-diverging states."""
        eta = np.zeros(6)
        nu = np.zeros(6)
        tau = np.array([10.0, 5.0, 2.0, 0.0, 0.0, 1.0])

        eta_next, nu_next = plant.step_rk4(eta, nu, tau, dt=0.02)

        assert not np.isnan(eta_next).any()
        assert not np.isnan(nu_next).any()
        assert eta_next[0] > 0.0  # Surge displacement forward
        assert eta_next[1] > 0.0  # Sway displacement to right
