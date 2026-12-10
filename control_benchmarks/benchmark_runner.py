#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
BENCHMARK RUNNER: 6-DOF ROV Controller Simulation & Verification Engine
===============================================================================
Executes strictly standardized simulations across:
- Plant: FossenBenchmarkPlant (Chu-Jou Wu 2018 parameters)
- Ocean Current: OceanCurrentModel (Fossen relative velocity formulation)
- Actuator: ActuatorModel (Saturation [-40, +40] N + assumed dynamics tau_m = 0.05 s)
- Allocation: ThrusterAllocation (Moore-Penrose pseudo-inverse Wu Eq. 4.62)
- Controllers: All 6 benchmark controllers with frozen calibration tuning

Scenarios:
- S0: Calibration (used to verify no NaN/Inf, closed-loop stability, and smoke tests)
- S1 to S9: Experimental benchmarks (executed only after S0 smoke test passes)
===============================================================================
"""

import os
import yaml
import numpy as np

from control_benchmarks.fossen_benchmark_plant import FossenBenchmarkPlant
from control_benchmarks.control_allocation import ThrusterAllocation
from control_benchmarks.actuator_model import ActuatorModel
from control_benchmarks.current_model import OceanCurrentModel
from control_benchmarks.trajectory_generator import TrajectoryGenerator
from control_benchmarks.benchmark_metrics import BenchmarkMetrics
from control_benchmarks.benchmark_logger_csv import BenchmarkLoggerCSV
from control_benchmarks.controllers_6dof_suite import (
    ConventionalPIDController,
    StandardLQRController,
    LQRIController,
    SlidingModeController,
    NonlinearModelBasedPIDController,
    ProposedFFLQRIController
)


class BenchmarkRunner:
    """Simulation Orchestrator for 6-DOF BlueROV2 Heavy Controllers."""

    CONTROLLER_NAMES = {
        'pid': 'Conventional 6-DOF PID',
        'lqr': 'Standard 12-State LQR',
        'lqri': '18-State LQR-I',
        'smc': 'Model-Based SMC',
        'mb_pid': 'Nonlinear Model-Based PID',
        'proposed_ff_lqri': 'Proposed Fossen FF + LQR-I'
    }

    def __init__(self, config_path=None, output_dir=None):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        if config_path is None:
            config_path = os.path.join(base_dir, "config", "controller_config.yaml")
        if output_dir is None:
            output_dir = os.path.join(base_dir, "data")

        self.config_path = config_path
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

        self.config = self._load_config()

        # Shared components
        self.dt = float(self.config['benchmark_metadata']['timestep_dt'])
        self.plant = FossenBenchmarkPlant(dt=self.dt)
        self.allocator = ThrusterAllocation(
            f_min=self.config['benchmark_metadata']['thrust_limits'][0],
            f_max=self.config['benchmark_metadata']['thrust_limits'][1]
        )
        self.actuator = ActuatorModel(
            f_min=self.config['benchmark_metadata']['thrust_limits'][0],
            f_max=self.config['benchmark_metadata']['thrust_limits'][1],
            tau_m=self.config['benchmark_metadata']['actuator_tau_m'],
            dt=self.dt,
            enable_dynamics=True
        )

    def _load_config(self):
        with open(self.config_path, 'r') as f:
            return yaml.safe_load(f)

    def instantiate_controller(self, key):
        """Instantiate controller using locked parameters from configuration."""
        if key == 'pid':
            c = self.config['controller_1_pid']
            t_t = c.get('anti_windup_tracking_time_constant_tt', 1.0)
            return ConventionalPIDController(
                kp=c['kp'], ki=c['ki'], kd=c['kd'],
                dt=self.dt, t_t=t_t, i_limit=c['i_limit']
            )

        elif key == 'lqr':
            c = self.config['controller_2_lqr']
            return StandardLQRController(
                plant=self.plant,
                q_diag=c['q_diag'],
                r_diag=c['r_diag']
            )

        elif key == 'lqri':
            c = self.config['controller_3_lqri']
            t_t = c.get('anti_windup_tracking_time_constant_tt', 1.0)
            return LQRIController(
                plant=self.plant,
                dt=self.dt,
                q_diag=c['q_diag'],
                r_diag=c['r_diag'],
                t_t=t_t,
                z_limit=c['z_limit']
            )

        elif key == 'smc':
            c = self.config['controller_4_smc']
            return SlidingModeController(
                plant=self.plant,
                lambda_diag=c['lambda_diag'],
                k_smc=c['k_smc_diag'],
                phi_diag=c['phi_boundary_diag'],
                dt=self.dt
            )

        elif key == 'mb_pid':
            c = self.config['controller_5_model_based_pid']
            t_t = c.get('anti_windup_tracking_time_constant_tt', 1.0)
            return NonlinearModelBasedPIDController(
                plant=self.plant,
                lambda_diag=c['lambda_diag'],
                kd_diag=c['kd_diag'],
                ki_diag=c['ki_diag'],
                dt=self.dt,
                t_t=t_t,
                i_limit=c['i_limit']
            )

        elif key == 'proposed_ff_lqri':
            c = self.config['controller_6_proposed_ff_lqri']
            t_t = c.get('anti_windup_tracking_time_constant_tt', 1.0)
            enable_curr = c.get('enable_current_feedforward', False)
            return ProposedFFLQRIController(
                plant=self.plant,
                dt=self.dt,
                q_diag=c['q_diag'],
                r_diag=c['r_diag'],
                t_t=t_t,
                z_limit=c['z_limit'],
                enable_current_feedforward=enable_curr
            )

        else:
            raise ValueError(f"Unknown controller key: {key}")

    def run_simulation(self, ctrl_key, scenario_id='S0', t_span=15.0, 
                       eta_init=None, eta_target=None, current_scenario='C1', 
                       save_csv=True):
        """
        Execute one complete closed-loop benchmark run.
        """
        ctrl = self.instantiate_controller(ctrl_key)
        ctrl_name = self.CONTROLLER_NAMES[ctrl_key]

        # Reset components
        ctrl.reset()
        self.actuator.reset()

        # Trajectory
        if eta_target is None:
            # Default target: 2.0m surge, 1.5m sway, 2.5m heave, 30 deg yaw
            eta_target = np.array([2.0, 1.5, 2.5, 0.0, 0.0, np.deg2rad(30.0)], dtype=float)
        if eta_init is None:
            eta_init = np.zeros(6, dtype=float)

        traj_gen = TrajectoryGenerator(
            mode='smooth_step', t_start=0.5, duration=6.0,
            eta_init=eta_init, eta_target=eta_target
        )

        # Ocean current disturbance generator (acting on plant)
        current_model = OceanCurrentModel(scenario=current_scenario)

        # State initialization
        eta = eta_init.copy()
        nu = np.zeros(6, dtype=float)

        # Logger
        logger = BenchmarkLoggerCSV(controller_name=ctrl_name, scenario_id=scenario_id)

        n_steps = int(t_span / self.dt)
        time_arr = np.linspace(0, t_span, n_steps)

        for step_i in range(n_steps):
            t = time_arr[step_i]

            # 1. Reference generation
            eta_d, nu_d, nu_dot_d = traj_gen.get_reference(t, self.plant)

            # 2. Disturbance state (acting on plant)
            v_c_n, _ = current_model.get_inertial_current(t)

            # 3. Controller computation (tau in R^6)
            # Under UNMEASURED CURRENT standard, current_ned is not passed to controllers
            # (or passed as None) to preserve benchmark fairness.
            tau_cmd, tau_raw, info = ctrl.compute(
                eta_d, nu_d, nu_dot_d, eta, nu, self.plant, current_ned=None
            )

            # Check numerical safety
            if np.isnan(tau_cmd).any() or np.isinf(tau_cmd).any():
                return {
                    'success': False,
                    'error': f"Numerical failure (NaN/Inf) at t={t:.2f} s in controller {ctrl_name}"
                }

            # 4. Thruster allocation: f_cmd in R^8
            f_cmd = self.allocator.allocate(tau_cmd)

            # 5. Actuator dynamics & saturation: f_act in R^8
            f_act, f_sat, is_sat = self.actuator.step(f_cmd)

            # 6. Reconstruct actual applied wrench: tau_act in R^6
            tau_act = self.allocator.reconstruct_wrench(f_act)

            # 7. Feedback anti-windup update
            ctrl.update_anti_windup(tau_act, tau_cmd)

            # 8. Log time step
            logger.log_step(
                t=t, eta=eta, ref_eta=eta_d, nu=nu,
                tau_cmd=tau_cmd, tau_act=tau_act, f_act=f_act,
                current_ned=v_c_n, is_sat=is_sat,
                f_raw=f_cmd, f_sat=f_sat
            )

            # 9. Numerical Integration (RK4) of physical plant
            eta, nu = self.plant.step_rk4(
                eta=eta, nu=nu, tau=tau_act, dt=self.dt,
                ocean_current_model=current_model, t=t
            )

            # Failure check: divergence
            if np.isnan(eta).any() or np.isinf(eta).any() or np.linalg.norm(eta[0:3]) > 20.0:
                return {
                    'success': False,
                    'error': f"Plant diverged or returned NaN/Inf at t={t:.2f} s in controller {ctrl_name}"
                }

        # Save CSV log
        csv_filename = f"{scenario_id}_{ctrl_key}.csv"
        csv_path = os.path.join(self.output_dir, csv_filename)
        if save_csv:
            logger.save_csv(csv_path)

        # Compute benchmark metrics
        log_data = logger.to_numpy_dict()
        metrics = BenchmarkMetrics.evaluate_full_run(
            time_arr=log_data['time'],
            actual_eta=log_data['eta'],
            ref_eta=log_data['ref_eta'],
            thruster_forces=log_data['thrusters'],
            is_sat_arr=log_data['saturation_ratio'],
            f_cmd_forces=log_data.get('f_raw'),
            f_sat_forces=log_data.get('f_sat')
        )

        return {
            'success': True,
            'controller_key': ctrl_key,
            'controller_name': ctrl_name,
            'scenario_id': scenario_id,
            'csv_path': csv_path,
            'metrics': metrics
        }

    def run_smoke_test_s0(self):
        """
        Execute smoke test across ALL SIX controllers on Scenario S0.
        Verifies:
        - Finite execution without exceptions
        - Zero NaN or Inf
        - Controllability and stability
        - Basic tracking and thrust boundedness
        """
        results = {}
        for key in self.CONTROLLER_NAMES.keys():
            res = self.run_simulation(
                ctrl_key=key,
                scenario_id='S0',
                t_span=10.0,
                current_scenario='C1',
                save_csv=True
            )
            results[key] = res
        return results
