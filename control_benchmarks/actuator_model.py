#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
ACTUATOR MODEL: Thruster Saturation & Assumed Actuator Dynamics
===============================================================================
Documentation Note:
- Thrust saturation limits [-40.0, +40.0] N per thruster follow Chu-Jou Wu (2018) Eq. 5.20.
- The 1st-order lag with time constant tau_m = 0.05 s is designated as an
  ASSUMED ACTUATOR MODEL, representing typical brushless ESC/motor inertia,
  and is NOT claimed as a universal physical T200 manufacturer specification.
- Parameters are fully configurable to support both instantaneous and dynamic studies.
===============================================================================
"""

import numpy as np


class ActuatorModel:
    """
    Modular Thruster Actuator Block:
    f_cmd -> Saturation ([-40, +40] N) -> Dynamics (1st-order LPF) -> f_act
    """

    MODEL_DESIGNATION = "assumed actuator model (1st-order low-pass filter + hard saturation)"

    def __init__(self, f_min=-40.0, f_max=40.0, tau_m=0.05, dt=0.02, n_thrusters=8, enable_dynamics=True):
        self.f_min = float(f_min)
        self.f_max = float(f_max)
        self.tau_m = float(tau_m)
        self.dt = float(dt)
        self.n_thrusters = int(n_thrusters)
        self.enable_dynamics = bool(enable_dynamics)

        # Internal state
        self.f_act = np.zeros(self.n_thrusters, dtype=float)
        self.f_prev = np.zeros(self.n_thrusters, dtype=float)
        self.slew_rate = np.zeros(self.n_thrusters, dtype=float)

    def reset(self, f_init=None):
        """Reset internal actuator states."""
        if f_init is not None:
            self.f_act = np.array(f_init, dtype=float).copy()
        else:
            self.f_act = np.zeros(self.n_thrusters, dtype=float)
        self.f_prev = self.f_act.copy()
        self.slew_rate = np.zeros(self.n_thrusters, dtype=float)

    def step(self, f_cmd):
        """
        Execute one actuator update cycle:
        1. Hard saturation clamping to [f_min, f_max]
        2. First-order lag integration if enabled
        3. Slew rate calculation
        
        Returns:
            f_act: Actual thrust produced by thrusters [N] (8,)
            f_sat: Commanded thrust clamped to physical limits [N] (8,)
            is_saturated: Boolean array indicating whether each thruster was clamped (8,)
        """
        f_cmd = np.asarray(f_cmd, dtype=float)
        
        # 1. Saturation stage
        is_saturated = (f_cmd > self.f_max) | (f_cmd < self.f_min)
        f_sat = np.clip(f_cmd, self.f_min, self.f_max)

        # 2. Dynamics stage (Assumed 1st-order motor response)
        if self.enable_dynamics and self.tau_m > 1e-6:
            # Discrete first-order filter: f_act(k) = (1 - alpha)*f_act(k-1) + alpha*f_sat(k)
            # where alpha = dt / (tau_m + dt)
            alpha = self.dt / (self.tau_m + self.dt)
            f_act = self.f_act + alpha * (f_sat - self.f_act)
        else:
            f_act = f_sat.copy()

        # 3. Slew rate calculation: [N/s]
        self.slew_rate = (f_act - self.f_prev) / self.dt
        self.f_prev = self.f_act.copy()
        self.f_act = f_act

        return self.f_act.copy(), f_sat, is_saturated

    def get_saturation_ratio(self, is_saturated):
        """Return fraction of thrusters currently saturated (0.0 to 1.0)."""
        return float(np.mean(is_saturated))
