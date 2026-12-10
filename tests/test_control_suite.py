#!/usr/bin/env python3
"""
Unit and Integration Test Suite for Control System Engineering Algorithms.
Tests:
1. Cross-Track Error (CTE) geometric projection.
2. Error Performance Indices: ITAE, ISE, IAE.
3. Transient Response Parameter Extraction: Rise Time (tr), Settling Time (ts), Max Overshoot (Mp), Steady-State Error (ess).
4. Frequency Domain FFT & Resonant Peak Detection.
5. Composite Control Quality Index (CQI) Benchmark Scoring.
"""

import math
import numpy as np
import pytest


def calculate_cte(cur_x, cur_y, waypoints):
    """Calculates perpendicular distance (CTE) from robot position to active line segment."""
    if len(waypoints) < 2:
        return 0.0
    min_d = float('inf')
    for i in range(len(waypoints) - 1):
        p1 = waypoints[i]
        p2 = waypoints[i + 1]
        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]
        seg_len_sq = dx * dx + dy * dy
        if seg_len_sq < 1e-6:
            continue
        u = max(0.0, min(1.0, ((cur_x - p1[0]) * dx + (cur_y - p1[1]) * dy) / seg_len_sq))
        proj_x = p1[0] + u * dx
        proj_y = p1[1] + u * dy
        d = math.hypot(cur_x - proj_x, cur_y - proj_y)
        if d < min_d:
            min_d = d
    return min_d if min_d != float('inf') else 0.0


def compute_kpi_integrals(times, errors):
    """Computes ITAE, ISE, and IAE numerical integrals using trapezoidal/Riemann sum."""
    itae = 0.0
    ise = 0.0
    iae = 0.0
    for i in range(1, len(times)):
        dt = times[i] - times[i - 1]
        t_mid = 0.5 * (times[i] + times[i - 1])
        e_abs_mid = 0.5 * (abs(errors[i]) + abs(errors[i - 1]))
        e_sq_mid = 0.5 * (errors[i] ** 2 + errors[i - 1] ** 2)
        itae += t_mid * e_abs_mid * dt
        ise += e_sq_mid * dt
        iae += e_abs_mid * dt
    return itae, ise, iae


def extract_transient_specs(times, actuals, setpoint, y0=0.0):
    """
    Extracts transient characteristics:
    - Rise Time tr (10% to 90%)
    - Settling Time ts (within +/-2% band)
    - Max Overshoot Mp (%)
    - Steady-state error ess
    """
    times = np.asarray(times)
    actuals = np.asarray(actuals)
    delta_step = abs(setpoint - y0)
    if delta_step < 1e-4:
        delta_step = 1.0

    # Overshoot
    if setpoint >= y0:
        peak_val = float(np.max(actuals))
        overshoot = peak_val - setpoint
    else:
        peak_val = float(np.min(actuals))
        overshoot = setpoint - peak_val
    mp = max(0.0, (overshoot / delta_step) * 100.0)

    # Rise time (10% to 90%)
    val_10 = y0 + 0.10 * (setpoint - y0)
    val_90 = y0 + 0.90 * (setpoint - y0)
    idx_10 = None
    idx_90 = None
    for i, val in enumerate(actuals):
        if idx_10 is None and ((setpoint >= y0 and val >= val_10) or (setpoint < y0 and val <= val_10)):
            idx_10 = i
        if idx_90 is None and ((setpoint >= y0 and val >= val_90) or (setpoint < y0 and val <= val_90)):
            idx_90 = i
            break

    tr = (times[idx_90] - times[idx_10]) if (idx_10 is not None and idx_90 is not None and idx_90 >= idx_10) else None

    # Settling time (+/- 2% tolerance band)
    band = 0.02 * delta_step
    outside = np.where(np.abs(actuals - setpoint) > band)[0]
    if len(outside) == 0:
        ts = times[0]
    elif outside[-1] < len(times) - 1:
        ts = times[outside[-1] + 1]
    else:
        ts = None

    # Steady-state error (last 15% samples)
    n_tail = max(2, int(len(actuals) * 0.15))
    ess = float(np.mean(np.abs(actuals[-n_tail:] - setpoint)))

    return {'tr': tr, 'ts': ts, 'mp': mp, 'ess': ess}


def extract_dominant_frequency(signal, sampling_rate=10.0):
    """Extracts dominant frequency using Fast Fourier Transform (FFT)."""
    detrended = signal - np.mean(signal)
    fft_vals = np.abs(np.fft.rfft(detrended))
    freqs = np.fft.rfftfreq(len(detrended), d=1.0 / sampling_rate)
    if len(freqs) <= 1:
        return 0.0, 0.0
    dom_idx = np.argmax(fft_vals[1:]) + 1
    return freqs[dom_idx], fft_vals[dom_idx]


def compute_cqi(m_yaw, m_depth, m_dist):
    """Computes composite Control Quality Index (0-100)."""
    s_yaw = max(0.0, min(100.0, 100.0 - 1.5 * m_yaw['mp'] - 10.0 * max(0.0, m_yaw['ess'] - 0.5)))
    s_depth = max(0.0, min(100.0, 100.0 - 1.5 * m_depth['mp'] - 15.0 * max(0.0, m_depth['ess'] - 0.05)))
    s_dist = max(0.0, min(100.0, 100.0 - 1.5 * m_dist['max_dev'] - 8.0 * max(0.0, m_dist['recov'] - 1.0)))
    return round(0.35 * s_yaw + 0.35 * s_depth + 0.30 * s_dist, 1)


# ==============================================================================
# TESTS
# ==============================================================================

def test_cross_track_error_collinear():
    """Points exactly on the segment should have 0 CTE."""
    wps = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0)]
    assert calculate_cte(5.0, 0.0, wps) == pytest.approx(0.0, abs=1e-5)
    assert calculate_cte(10.0, 5.0, wps) == pytest.approx(0.0, abs=1e-5)


def test_cross_track_error_perpendicular():
    """Offset of 2.5m should yield CTE of 2.5m."""
    wps = [(0.0, 0.0), (10.0, 0.0)]
    # Robot at (4.0, 2.5) -> perpendicular distance is exactly 2.5
    assert calculate_cte(4.0, 2.5, wps) == pytest.approx(2.5, abs=1e-4)
    # Robot at (4.0, -1.8) -> distance is 1.8
    assert calculate_cte(4.0, -1.8, wps) == pytest.approx(1.8, abs=1e-4)


def test_kpi_integrals_analytical():
    """
    Test ITAE, ISE, IAE against known analytical integrals.
    Let e(t) = e^(-t) over [0, 5].
    Integral e(t) dt = 1 - e^-5 ~= 0.99326
    Integral e^2(t) dt = 0.5 * (1 - e^-10) ~= 0.49997
    Integral t * e(t) dt = 1 - 6 * e^-5 ~= 0.95957
    """
    t = np.linspace(0, 5.0, 501)
    e = np.exp(-t)
    itae, ise, iae = compute_kpi_integrals(t, e)
    assert iae == pytest.approx(0.993, rel=1e-2)
    assert ise == pytest.approx(0.500, rel=1e-2)
    assert itae == pytest.approx(0.960, rel=1e-2)


def test_transient_specs_second_order():
    """
    Test transient parameter extraction for a canonical second-order underdamped system:
    G(s) = omega_n^2 / (s^2 + 2*zeta*omega_n*s + omega_n^2)
    With omega_n = 2.0, zeta = 0.5 (theoretical Mp = exp(-pi*zeta/sqrt(1-zeta^2))*100% = 16.3%)
    """
    wn = 2.0
    zeta = 0.5
    wd = wn * np.sqrt(1 - zeta**2)
    phi = np.arctan(np.sqrt(1 - zeta**2) / zeta)
    
    t = np.linspace(0, 8.0, 801)
    # Analytical step response: y(t) = 1 - (e^(-zeta*wn*t) / sqrt(1-zeta^2)) * sin(wd*t + phi)
    y = 1.0 - (np.exp(-zeta * wn * t) / np.sqrt(1 - zeta**2)) * np.sin(wd * t + phi)
    
    specs = extract_transient_specs(t, y, setpoint=1.0, y0=0.0)
    # Theoretical overshoot is 16.3%
    assert specs['mp'] == pytest.approx(16.3, abs=0.5)
    # Theoretical settling time (within 2%) ts ~= 4 / (zeta * wn) = 4 / (0.5 * 2.0) = 4.0 s
    assert specs['ts'] == pytest.approx(3.8, abs=0.5)
    # Steady-state error should be ~0.0
    assert specs['ess'] < 0.01


def test_fft_dominant_frequency():
    """
    Verify FFT correctly extracts sinusoidal frequency component.
    Inject 1.5 Hz sine wave into 10 Hz sampled signal.
    """
    fs = 10.0
    t = np.arange(0, 12.8, 1.0 / fs) # 128 samples
    freq_true = 1.5
    signal = 5.0 * np.sin(2 * np.pi * freq_true * t)
    
    f_dom, amp = extract_dominant_frequency(signal, sampling_rate=fs)
    assert f_dom == pytest.approx(freq_true, abs=0.1)
    assert amp > 100.0


def test_cqi_scoring_excellent():
    """Test CQI score yields high grade for well-tuned controller."""
    m_yaw = {'tr': '1.2s', 'ts': '2.5s', 'mp': 3.5, 'ess': 0.1, 'itae': 12.0}
    m_depth = {'tr': '1.5s', 'ts': '3.0s', 'mp': 2.0, 'ess': 0.02, 'itae': 8.0}
    m_dist = {'max_dev': 4.0, 'recov': 1.8}
    
    cqi = compute_cqi(m_yaw, m_depth, m_dist)
    assert cqi >= 90.0, f"Expected CQI >= 90, got {cqi}"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

