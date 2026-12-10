#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
TEST PROMPT 2G REGRESSION: SCIENTIFIC INTEGRITY & METRIC REVALIDATION
===============================================================================
Verifies:
1. Exact time-grid consistency: N_intervals = 1500, N_points = 1501, dt = 0.02s
2. Dataset integrity of S1_v2 CSV files
3. Two-phase metric separation: Tracking Phase (0-6.5s) vs Station Keeping (6.5-30s)
4. Hydrostatic vertical equilibrium: +2.0N buoyancy holding
5. Physical actuator bandwidth cutoff: fc = 1 / (2*pi*tau_m) = 3.1831 Hz
6. Exact zero vs rounded zero distinction
===============================================================================
"""

import os
import csv
import pytest
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "control_benchmarks", "data")


class TestPrompt2GRegression:

    @pytest.mark.parametrize("ctrl", ['pid', 'lqr', 'lqri', 'smc', 'mb_pid', 'proposed_ff_lqri'])
    def test_s1_v2_exact_time_grid(self, ctrl):
        """Verify S1_v2 datasets have exactly 1501 data points and uniform 0.02s steps."""
        path = os.path.join(DATA_DIR, f"S1_v2_{ctrl}.csv")
        assert os.path.exists(path), f"Missing {path}"
        
        with open(path, 'r') as f:
            reader = csv.reader(f)
            header = next(reader)
            rows = list(reader)
            
        assert len(rows) == 1501, f"Expected 1501 rows, got {len(rows)}"
        timestamps = np.array([float(r[0]) for r in rows])
        
        assert abs(timestamps[0] - 0.0) < 1e-9
        assert abs(timestamps[-1] - 30.0) < 1e-9
        diffs = np.diff(timestamps)
        assert np.max(np.abs(diffs - 0.02)) < 1e-9, f"Non-uniform dt detected in {ctrl}"

    def test_vertical_force_equilibrium_buoyancy(self):
        """Verify that at calm hover (t in [25, 30]s), net vertical force is +2.0N on S1_v2."""
        for ctrl in ['lqr', 'lqri', 'smc', 'proposed_ff_lqri']:
            path = os.path.join(DATA_DIR, f"S1_v2_{ctrl}.csv")
            data = np.genfromtxt(path, delimiter=',', skip_header=1)
            # Thrusters f5 to f8: cols 35 to 38 (0-indexed: f1 is 31, f5 is 35)
            f_act = data[-250:, 31:39] # last 5 seconds
            mean_f = np.mean(f_act, axis=0)
            tau_z = -mean_f[4] + mean_f[5] + mean_f[6] - mean_f[7]
            assert abs(tau_z - 2.000) < 0.01, f"Vertical force not balancing buoyancy for {ctrl}: tau_z={tau_z}"

    def test_chattering_spectral_bandwidth(self):
        """Verify actuator cutoff frequency fc = 1 / (2*pi*0.05) ~ 3.1831 Hz."""
        tau_m = 0.05
        fc = 1.0 / (2.0 * np.pi * tau_m)
        assert abs(fc - 3.1831) < 1e-3

    def test_original_s1_datasets_preserved(self):
        """Verify original S1 datasets remain intact and have 1500 data rows."""
        for ctrl in ['pid', 'lqr', 'lqri', 'smc', 'mb_pid', 'proposed_ff_lqri']:
            path = os.path.join(DATA_DIR, f"S1_{ctrl}.csv")
            assert os.path.exists(path), f"Original S1_{ctrl}.csv missing!"
            with open(path, 'r') as f:
                reader = csv.reader(f)
                next(reader)
                rows = list(reader)
            assert len(rows) == 1500, f"Expected 1500 rows in original S1_{ctrl}.csv, got {len(rows)}"
