#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
TRAJECTORY GENERATOR: Continuous 6-DOF References for BlueROV2 Heavy
===============================================================================
Generates reference trajectories:
- eta_d(t)       : Desired position and attitude [x, y, z, phi, theta, psi]^T in NED
- nu_d(t)        : Desired linear and angular velocities in BODY
- nu_dot_d(t)    : Desired linear and angular accelerations in BODY

Uses C2-continuous quintic smoothstep interpolations to provide smooth,
physically achievable feedforward profiles without infinite jerk transients.
===============================================================================
"""

import numpy as np


def wrap_to_pi(angle):
    """Wrap angle to [-pi, pi)."""
    return (angle + np.pi) % (2.0 * np.pi) - np.pi


class TrajectoryGenerator:
    """Generates continuous reference trajectories for 6-DOF benchmarks."""

    def __init__(self, mode='smooth_step', t_start=1.0, duration=8.0, 
                 eta_init=None, eta_target=None):
        self.mode = mode
        self.t_start = float(t_start)
        self.duration = float(duration)
        self.t_end = self.t_start + self.duration

        if eta_init is None:
            self.eta_init = np.zeros(6, dtype=float)
        else:
            self.eta_init = np.array(eta_init, dtype=float).copy()

        if eta_target is None:
            # Default target: 2.0m surge, 1.5m sway, 2.5m heave (depth), 30 deg yaw
            self.eta_target = np.array([2.0, 1.5, 2.5, 0.0, 0.0, np.deg2rad(30.0)], dtype=float)
        else:
            self.eta_target = np.array(eta_target, dtype=float).copy()

    def get_reference(self, t, plant=None):
        """
        Evaluate reference at time t.
        Returns:
            eta_d: Desired pose [x, y, z, phi, theta, psi] in NED (yaw wrapped)
            nu_d: Desired body velocity [u, v, w, p, q, r]
            nu_dot_d: Desired body acceleration [u_dot, v_dot, w_dot, p_dot, q_dot, r_dot]
        """
        eta_d = np.zeros(6, dtype=float)
        eta_dot_d = np.zeros(6, dtype=float)
        eta_ddot_d = np.zeros(6, dtype=float)

        if self.mode == 'hover':
            eta_d = self.eta_target.copy()

        elif self.mode == 'step':
            if t < self.t_start:
                eta_d = self.eta_init.copy()
            else:
                eta_d = self.eta_target.copy()

        elif self.mode == 'smooth_step':
            if t < self.t_start:
                eta_d = self.eta_init.copy()
            elif t >= self.t_end:
                eta_d = self.eta_target.copy()
            else:
                # Quintic polynomial interpolation: s(tau) = 10*tau^3 - 15*tau^4 + 6*tau^5
                tau = (t - self.t_start) / self.duration
                s = 10.0 * tau**3 - 15.0 * tau**4 + 6.0 * tau**5
                s_dot = (30.0 * tau**2 - 60.0 * tau**3 + 30.0 * tau**4) / self.duration
                s_ddot = (60.0 * tau - 180.0 * tau**2 + 120.0 * tau**3) / (self.duration**2)

                delta_eta = self.eta_target - self.eta_init
                # Special wrap for angular distance in yaw
                delta_eta[5] = wrap_to_pi(self.eta_target[5] - self.eta_init[5])

                eta_d = self.eta_init + s * delta_eta
                eta_dot_d = s_dot * delta_eta
                eta_ddot_d = s_ddot * delta_eta

        elif self.mode == 'circular':
            # Horizontal circle tracking at constant depth
            radius = 2.0
            omega = 2.0 * np.pi / 20.0  # 20 s period
            depth = 2.5
            
            eta_d[0] = radius * np.cos(omega * t)
            eta_d[1] = radius * np.sin(omega * t)
            eta_d[2] = depth
            eta_d[5] = wrap_to_pi(omega * t + np.pi / 2.0)  # Tangential heading

            eta_dot_d[0] = -radius * omega * np.sin(omega * t)
            eta_dot_d[1] = radius * omega * np.cos(omega * t)
            eta_dot_d[5] = omega

            eta_ddot_d[0] = -radius * (omega**2) * np.cos(omega * t)
            eta_ddot_d[1] = -radius * (omega**2) * np.sin(omega * t)

        eta_d[5] = wrap_to_pi(eta_d[5])

        # Convert inertial NED velocities to BODY velocities using plant kinematics
        if plant is not None:
            J = plant.kinematics_jacobian(eta_d)
            J_inv = np.linalg.pinv(J)
            nu_d = J_inv @ eta_dot_d
            nu_dot_d = J_inv @ eta_ddot_d  # First-order approximation of nu_dot_d
        else:
            # Approximate with rotation matrix only
            psi = eta_d[5]
            c_psi, s_psi = np.cos(psi), np.sin(psi)
            R_z = np.array([
                [c_psi, s_psi, 0.0],
                [-s_psi, c_psi, 0.0],
                [0.0, 0.0, 1.0]
            ])
            nu_d = np.zeros(6, dtype=float)
            nu_d[0:3] = R_z @ eta_dot_d[0:3]
            nu_d[5] = eta_dot_d[5]

            nu_dot_d = np.zeros(6, dtype=float)
            nu_dot_d[0:3] = R_z @ eta_ddot_d[0:3]
            nu_dot_d[5] = eta_ddot_d[5]

        return eta_d, nu_d, nu_dot_d
