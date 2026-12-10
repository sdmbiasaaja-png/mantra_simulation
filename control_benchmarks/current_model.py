#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
OCEAN CURRENT MODEL: 6-DOF Fossen Relative Current Formulation
===============================================================================
Mathematical Foundation:
- Thor I. Fossen (2021), "Handbook of Marine Craft Hydrodynamics and Motion Control",
  Chapter 8: Environmental Disturbances & Relative Velocity Modeling.

Formulation:
- Irrotational ocean current defined in inertial NED frame:
    v_c^n = [u_c^n, v_c^n, w_c^n]^T
- Body-frame transformation:
    v_c^b = (R_b^n)^T * v_c^n
    nu_c^b = [v_c^b; 0, 0, 0]^T
- Relative velocity in BODY frame:
    nu_r = nu - nu_c^b
- Acceleration of body-frame current:
    dot(v_c^b) = (R_b^n)^T * dot(v_c^n) - S(omega) * v_c^b
  where S(omega) is the skew-symmetric matrix of angular velocity omega = [p, q, r]^T.
  Note: For constant NED current, dot(v_c^n) = 0, reducing to:
    dot(v_c^b) = -S(omega) * v_c^b.
  For time-varying current, the term (R_b^n)^T * dot(v_c^n) is explicitly retained.

Defined Benchmark Scenarios:
- C0: Calm water (0.0 m/s)
- C1: Constant 0.25 m/s nominal current (angle 45 deg horizontal)
- C2: Fluctuation 0.25 m/s +- 10% (0.225 - 0.275 m/s)
- C3: Stress test 0.50 m/s (angle 45 deg horizontal)
- C4: Synthetic time-varying current with dynamic angle and velocity changes
===============================================================================
"""

import numpy as np


class OceanCurrentModel:
    """Ocean Current Disturbance Generator with Exact Fossen Transformation."""

    SCENARIOS = {
        'C0': 'Calm water (Vc = 0.0 m/s)',
        'C1': 'Constant nominal current (Vc = 0.25 m/s, dir = 45 deg)',
        'C2': 'Fluctuating current (Vc = 0.25 +- 10%, dir = 45 deg)',
        'C3': 'Stress test current (Vc = 0.50 m/s, dir = 45 deg)',
        'C4': 'Synthetic time-varying multi-axis current'
    }

    def __init__(self, scenario='C1', custom_params=None):
        self.scenario = scenario.upper()
        self.custom_params = custom_params or {}

    @staticmethod
    def skew_symmetric(omega):
        """Construct skew-symmetric cross-product matrix S(omega)."""
        p, q, r = omega[0], omega[1], omega[2]
        return np.array([
            [0.0, -r,   q],
            [r,    0.0, -p],
            [-q,   p,   0.0]
        ], dtype=float)

    def get_inertial_current(self, t):
        """
        Compute inertial NED current vector v_c^n [m/s] and its time derivative dot(v_c^n) [m/s^2].
        """
        if self.scenario == 'C0':
            v_c_n = np.zeros(3, dtype=float)
            v_c_n_dot = np.zeros(3, dtype=float)

        elif self.scenario == 'C1':
            # Nominal benchmark: Vc = 0.25 m/s at 45 degrees in horizontal plane
            v_mag = 0.25
            angle = np.deg2rad(45.0)
            v_c_n = np.array([v_mag * np.cos(angle), v_mag * np.sin(angle), 0.0], dtype=float)
            v_c_n_dot = np.zeros(3, dtype=float)

        elif self.scenario == 'C2':
            # Vc = 0.25 m/s +- 10% sinusoidal perturbation (f = 0.05 Hz)
            v_base = 0.25
            delta_v = 0.025  # 10%
            omega_wave = 2.0 * np.pi * 0.05
            v_mag = v_base + delta_v * np.sin(omega_wave * t)
            v_mag_dot = delta_v * omega_wave * np.cos(omega_wave * t)

            angle = np.deg2rad(45.0)
            v_c_n = np.array([v_mag * np.cos(angle), v_mag * np.sin(angle), 0.0], dtype=float)
            v_c_n_dot = np.array([v_mag_dot * np.cos(angle), v_mag_dot * np.sin(angle), 0.0], dtype=float)

        elif self.scenario == 'C3':
            # Stress test: Vc = 0.50 m/s at 45 degrees
            v_mag = 0.50
            angle = np.deg2rad(45.0)
            v_c_n = np.array([v_mag * np.cos(angle), v_mag * np.sin(angle), 0.0], dtype=float)
            v_c_n_dot = np.zeros(3, dtype=float)

        elif self.scenario == 'C4':
            # Synthetic 3D time-varying current
            # u_c(t) = 0.25 + 0.05*sin(0.1*t)
            # v_c(t) = 0.15*cos(0.08*t)
            # w_c(t) = 0.02*sin(0.05*t)
            v_c_n = np.array([
                0.25 + 0.05 * np.sin(0.1 * t),
                0.15 * np.cos(0.08 * t),
                0.02 * np.sin(0.05 * t)
            ], dtype=float)
            v_c_n_dot = np.array([
                0.005 * np.cos(0.1 * t),
                -0.012 * np.sin(0.08 * t),
                0.001 * np.cos(0.05 * t)
            ], dtype=float)

        else:
            # Fallback to zero
            v_c_n = np.zeros(3, dtype=float)
            v_c_n_dot = np.zeros(3, dtype=float)

        return v_c_n, v_c_n_dot

    def get_current(self, t, eta, nu):
        """
        Evaluate full 6-DOF current vectors in BODY frame:
        Returns:
            nu_c_b: 6-vector [u_c^b, v_c^b, w_c^b, 0, 0, 0]^T
            nu_c_b_dot: 6-vector [dot(v_c^b); 0, 0, 0]^T
            nu_r: Relative velocity in body frame [nu - nu_c_b]
        """
        phi, theta, psi = eta[3], eta[4], eta[5]
        omega = nu[3:6]  # [p, q, r]^T

        # Inertial NED current
        v_c_n, v_c_n_dot = self.get_inertial_current(t)

        # Rotation matrix R_b^n from BODY to NED
        c_phi, s_phi = np.cos(phi), np.sin(phi)
        c_th, s_th   = np.cos(theta), np.sin(theta)
        c_psi, s_psi = np.cos(psi), np.sin(psi)

        R_b_n = np.array([
            [c_psi * c_th,  c_psi * s_th * s_phi - s_psi * c_phi,  c_psi * s_th * c_phi + s_psi * s_phi],
            [s_psi * c_th,  s_psi * s_th * s_phi + c_psi * c_phi,  s_psi * s_th * c_phi - c_psi * s_phi],
            [-s_th,         c_th * s_phi,                          c_th * c_phi]
        ], dtype=float)

        # Transpose gives R_n^b (NED to BODY)
        R_n_b = R_b_n.T

        # v_c^b = (R_b^n)^T * v_c^n
        v_c_b = R_n_b @ v_c_n

        # dot(v_c^b) = (R_b^n)^T * dot(v_c^n) - S(omega) * v_c_b
        S_omega = self.skew_symmetric(omega)
        v_c_b_dot = R_n_b @ v_c_n_dot - S_omega @ v_c_b

        # Form 6-DOF vectors with zero rotational current (irrotational flow assumption)
        nu_c_b = np.zeros(6, dtype=float)
        nu_c_b[0:3] = v_c_b

        nu_c_b_dot = np.zeros(6, dtype=float)
        nu_c_b_dot[0:3] = v_c_b_dot

        nu_r = nu - nu_c_b

        return nu_c_b, nu_c_b_dot, nu_r
