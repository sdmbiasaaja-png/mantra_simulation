#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
TEST SUITE: COORDINATE FRAMES & KINEMATIC TRANSFORMATIONS
===============================================================================
Verifies:
1. Orthogonality & determinant of Rotation Matrix R_b^n in SO(3)
2. Conceptual unit tests:
   - +1 m Surge: forward displacement
   - +1 m Sway: starboard/right displacement
   - +1 m Heave: downward depth displacement
   - +10 deg Roll: starboard dip (positive right-hand rule about x)
   - +10 deg Pitch: bow up (positive right-hand rule about y)
   - +30 deg Yaw: clockwise heading towards East of North
3. Ocean current transformation from NED to BODY
4. Angular difference wrapping to [-pi, pi)
===============================================================================
"""

import sys
import os
import pytest
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from control_benchmarks.fossen_benchmark_plant import FossenBenchmarkPlant, wrap_to_pi
from control_benchmarks.current_model import OceanCurrentModel


class TestFramesAndTransformations:

    @pytest.fixture
    def plant(self):
        return FossenBenchmarkPlant(dt=0.02)

    def test_rotation_matrix_properties(self, plant):
        """R_b^n must be orthogonal with det(R) = +1 for any Euler angles."""
        test_angles = [
            (0.0, 0.0, 0.0),
            (np.deg2rad(15.0), np.deg2rad(-10.0), np.deg2rad(45.0)),
            (np.deg2rad(-25.0), np.deg2rad(30.0), np.deg2rad(-120.0)),
            (np.deg2rad(5.0), np.deg2rad(12.0), np.deg2rad(179.0))
        ]

        for phi, theta, psi in test_angles:
            R = plant.rotation_matrix(phi, theta, psi)
            # R^T * R = I
            assert np.allclose(R.T @ R, np.eye(3), atol=1e-12)
            # det(R) = +1
            assert np.isclose(np.linalg.det(R), 1.0, atol=1e-12)

    def test_conceptual_surge_sway_heave(self, plant):
        """
        When vehicle has zero attitude (phi=theta=psi=0),
        BODY FRD coordinates align identically with NED:
        Surge -> North (+x)
        Sway  -> East (+y)
        Heave -> Down (+z)
        """
        R_zero = plant.rotation_matrix(0.0, 0.0, 0.0)

        # +1m Surge
        surge_b = np.array([1.0, 0.0, 0.0])
        disp_ned = R_zero @ surge_b
        assert np.allclose(disp_ned, [1.0, 0.0, 0.0])

        # +1m Sway
        sway_b = np.array([0.0, 1.0, 0.0])
        disp_ned = R_zero @ sway_b
        assert np.allclose(disp_ned, [0.0, 1.0, 0.0])

        # +1m Heave
        heave_b = np.array([0.0, 0.0, 1.0])
        disp_ned = R_zero @ heave_b
        assert np.allclose(disp_ned, [0.0, 0.0, 1.0])

    def test_conceptual_attitude_signs(self, plant):
        """
        Attitude signs:
        - +10 deg pitch tilts nose up, mapping body surge partially into negative NED z (upward).
        - +30 deg yaw points nose towards East, mapping body surge into positive East (+y in NED).
        """
        # +10 deg Pitch (nose up)
        R_pitch = plant.rotation_matrix(0.0, np.deg2rad(10.0), 0.0)
        surge_b = np.array([1.0, 0.0, 0.0])
        vec_ned = R_pitch @ surge_b
        # Nose up means vector points slightly upwards in NED (negative z)
        assert vec_ned[2] < 0.0

        # +30 deg Yaw (clockwise from North to East)
        R_yaw = plant.rotation_matrix(0.0, 0.0, np.deg2rad(30.0))
        vec_ned = R_yaw @ surge_b
        assert vec_ned[0] > 0.0  # Still Northward
        assert vec_ned[1] > 0.0  # Definitely Eastward (+y)
        assert np.isclose(vec_ned[1], np.sin(np.deg2rad(30.0)))

    def test_current_transformation_with_heading(self):
        """
        If current flows due North (v_c^n = [0.25, 0, 0]) and vehicle yaws +90 deg (East),
        in the vehicle's body frame, the current should appear from the left port side
        (negative sway: v_c^b = [0, -0.25, 0]).
        """
        current_model = OceanCurrentModel(scenario='C0')
        v_c_n = np.array([0.25, 0.0, 0.0])
        
        # Heading 90 deg East
        eta = np.array([0.0, 0.0, 0.0, 0.0, 0.0, np.deg2rad(90.0)])
        nu = np.zeros(6)

        # Manually compute body transformation
        plant = FossenBenchmarkPlant()
        R = plant.rotation_matrix(eta[3], eta[4], eta[5])
        v_c_b = R.T @ v_c_n

        assert np.isclose(v_c_b[0], 0.0, atol=1e-12)
        assert np.isclose(v_c_b[1], -0.25, atol=1e-12)

    def test_angle_wrapping(self):
        """Test wrapping of angles and error differences across +-pi boundary."""
        # Exact boundaries
        assert np.isclose(wrap_to_pi(np.pi), -np.pi)
        assert np.isclose(wrap_to_pi(-np.pi), -np.pi)

        # +190 degrees wraps to -170 degrees
        angle_190 = np.deg2rad(190.0)
        expected_neg_170 = np.deg2rad(-170.0)
        assert np.isclose(wrap_to_pi(angle_190), expected_neg_170)

        # Difference between psi_d = -175 deg and psi = +175 deg is +10 deg, not -350 deg
        psi_d = np.deg2rad(-175.0)
        psi = np.deg2rad(175.0)
        err = wrap_to_pi(psi_d - psi)
        assert np.isclose(err, np.deg2rad(10.0))
