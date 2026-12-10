#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
THRUSTER ALLOCATION MODULE: Chu-Jou Wu (2018) BlueROV2 Heavy Formulation
===============================================================================
Authoritative Reference:
- Chu-Jou Wu (2018), Equation 4.62 & Equation 4.64-4.65.

Configuration:
- 8 BlueRobotics T200 thrusters:
    T1 - T4: 4 horizontal thrusters canted at 45 degrees
    T5 - T8: 4 vertical thrusters
- Allocation formulation:
    tau = T * f
    f_cmd = pinv(T) * tau_cmd  (Moore-Penrose pseudo-inverse)
- All controllers MUST use this exact same allocator interface.
===============================================================================
"""

import numpy as np


class ThrusterAllocation:
    """Authoritative Thruster Allocation for BlueROV2 Heavy."""

    def __init__(self, f_min=-40.0, f_max=40.0, characteristic_length=0.457):
        """
        f_min, f_max: Thrust limits [N] per thruster (Wu 2018 Eq. 5.20).
        characteristic_length: Reference length [m] for condition number scaling.
        """
        self.f_min = float(f_min)
        self.f_max = float(f_max)
        self.L_c = float(characteristic_length)

        # ---------------------------------------------------------------------
        # Thruster Allocation Matrix T (Wu 2018 Equation 4.62)
        # Dimensions: 6 x 8
        # Rows: Surge (N), Sway (N), Heave (N), Roll (Nm), Pitch (Nm), Yaw (Nm)
        # Columns: Thrusters 1 to 8
        # ---------------------------------------------------------------------
        self.T = np.array([
            [ 0.707,   0.707,  -0.707,  -0.707,   0.000,   0.000,   0.000,   0.000],
            [-0.707,   0.707,  -0.707,   0.707,   0.000,   0.000,   0.000,   0.000],
            [ 0.000,   0.000,   0.000,   0.000,  -1.000,   1.000,   1.000,  -1.000],
            [ 0.060,  -0.060,   0.060,  -0.060,  -0.218,  -0.218,   0.218,   0.218],
            [ 0.060,   0.060,  -0.060,  -0.060,   0.120,  -0.120,   0.120,  -0.120],
            [-0.1888,  0.1888,  0.1888, -0.1888,  0.000,   0.000,   0.000,   0.000]
        ], dtype=float)

        # Moore-Penrose Pseudoinverse (Wu 2018 Eq. 4.64)
        self.T_pinv = np.linalg.pinv(self.T)

        # Precompute matrix properties
        self._analyze_matrix()

    def _analyze_matrix(self):
        """Analyze rank, singular values, and raw vs scaled condition numbers."""
        self.rank = int(np.linalg.matrix_rank(self.T))
        self.singular_values = np.linalg.svd(self.T, compute_uv=False)
        self.sigma_max = float(self.singular_values[0])
        self.sigma_min = float(self.singular_values[-1])
        self.raw_condition_number = float(self.sigma_max / self.sigma_min)

        # Scaled Condition Number using Characteristic Length Scaling:
        # Rows 1-3 have units [-], Rows 4-6 have units [m].
        # Divide moment rows by L_c (or multiply force rows by 1/L_c) to harmonize dimensions:
        W_scale = np.diag([1.0, 1.0, 1.0, 1.0 / self.L_c, 1.0 / self.L_c, 1.0 / self.L_c])
        T_scaled_dim = W_scale @ self.T
        sv_scaled_dim = np.linalg.svd(T_scaled_dim, compute_uv=False)
        self.scaled_condition_number = float(sv_scaled_dim[0] / sv_scaled_dim[-1])

        # Also compute row-norm equilibrated condition number:
        row_norms = np.linalg.norm(self.T, axis=1, keepdims=True)
        T_equilibrated = self.T / row_norms
        sv_equil = np.linalg.svd(T_equilibrated, compute_uv=False)
        self.equilibrated_condition_number = float(sv_equil[0] / sv_equil[-1])

    def allocate(self, tau_cmd):
        """
        Allocate 6-DOF commanded generalized wrench to 8 thruster commands.
        Returns:
            f_cmd: 8-element numpy array of commanded thruster forces [N].
        """
        f_cmd = self.T_pinv @ tau_cmd
        return f_cmd

    def reconstruct_wrench(self, f):
        """
        Reconstruct generalized wrench tau = T * f from thruster forces.
        """
        return self.T @ f

    def evaluate_reconstruction(self, tau_cmd, f):
        """
        Evaluate reconstruction fidelity ||T * f - tau_cmd||.
        Returns:
            tau_rec: Reconstructed wrench [6,]
            recon_error_norm: Euclidean norm of residual wrench [float]
        """
        tau_rec = self.reconstruct_wrench(f)
        recon_error_norm = float(np.linalg.norm(tau_rec - tau_cmd))
        return tau_rec, recon_error_norm
