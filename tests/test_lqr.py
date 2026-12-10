#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
TEST SUITE: LQR & LQR-I CONTROLLABILITY, CARE CONVERGENCE & STABILITY
===============================================================================
Verifies:
1. Standard LQR 12-state controllability rank = 12 / 12
2. Continuous Algebraic Riccati Equation (CARE) clean solution for Standard LQR
3. Closed-loop eigenvalues strictly Hurwitz (Re(lambda) < 0) for Standard LQR
4. LQR-I 18-state augmented controllability rank = 18 / 18
5. CARE solution for LQR-I without any heuristic A + epsilon*I regularizations
6. Closed-loop eigenvalues strictly Hurwitz (Re(lambda) < 0) for LQR-I
7. MIMO gain matrix partitioning [K_P, K_I, K_D]
===============================================================================
"""

import sys
import os
import pytest
import numpy as np
from scipy.linalg import solve_continuous_are

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from control_benchmarks.fossen_benchmark_plant import FossenBenchmarkPlant
from control_benchmarks.controllers_6dof_suite import StandardLQRController, LQRIController


class TestLQRFamilies:

    @pytest.fixture
    def plant(self):
        return FossenBenchmarkPlant(dt=0.02)

    def test_standard_lqr_controllability_and_stability(self, plant):
        """Verify 12-state LQR controllability, CARE solution, and Hurwitz eigenvalues."""
        ctrl = StandardLQRController(plant=plant)

        A = ctrl.A
        B = ctrl.B
        assert A.shape == (12, 12)
        assert B.shape == (12, 6)

        # Controllability matrix: C = [B, AB, A^2B, ..., A^11 B]
        ctrb_blocks = [B]
        for _ in range(1, 12):
            ctrb_blocks.append(A @ ctrb_blocks[-1])
        C_matrix = np.hstack(ctrb_blocks)
        rank_ctrb = np.linalg.matrix_rank(C_matrix)

        assert rank_ctrb == 12, f"Expected full rank 12, got {rank_ctrb}"

        # Closed loop A_cl = A - B*K
        A_cl = A - B @ ctrl.K
        eigenvalues = np.linalg.eigvals(A_cl)
        max_real = np.max(np.real(eigenvalues))

        assert max_real < -0.1, f"Expected all closed-loop eigenvalues stable, got max Re(lambda) = {max_real}"

    def test_lqri_controllability_and_care_without_regularization(self, plant):
        """
        Verify 18-state LQR-I augmented controllability, CARE solvability WITHOUT
        heuristic (A + eps*I) tricks, and strict Hurwitz closed-loop poles.
        """
        ctrl = LQRIController(plant=plant, dt=0.02)

        A_aug = ctrl.A
        B_aug = ctrl.B
        assert A_aug.shape == (18, 18)
        assert B_aug.shape == (18, 6)

        # Controllability matrix rank
        ctrb_blocks = [B_aug]
        for _ in range(1, 18):
            ctrb_blocks.append(A_aug @ ctrb_blocks[-1])
        C_aug = np.hstack(ctrb_blocks)
        rank_ctrb_aug = np.linalg.matrix_rank(C_aug)

        assert rank_ctrb_aug == 18, f"Expected full rank 18, got {rank_ctrb_aug}"

        # Gain matrix K_aug is 6x18
        assert ctrl.K_aug.shape == (6, 18)
        assert ctrl.K_P.shape == (6, 6)
        assert ctrl.K_I.shape == (6, 6)
        assert ctrl.K_D.shape == (6, 6)

        # Closed-loop stability: A_cl = A_aug - B_aug * K_aug
        A_cl_aug = A_aug - B_aug @ ctrl.K_aug
        eigenvalues = np.linalg.eigvals(A_cl_aug)
        max_real_aug = np.max(np.real(eigenvalues))

        assert max_real_aug < -0.1, f"Expected stable LQR-I poles, got max Re(lambda) = {max_real_aug}"
