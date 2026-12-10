#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
S1_v2 EXECUTION: EXACT MATHEMATICALLY CONSISTENT TIME GRID
===============================================================================
Executes S1_v2 with exact uniform time step:
- Duration: 30.00 s
- dt: 0.02000000 s exact (zero dilation)
- N_intervals: 1500
- N_points: 1501 (inclusive endpoints [0.00, 30.00] s)
- Datasets saved as S1_v2_{controller}.csv in control_benchmarks/data/
- Original S1_{controller}.csv preserved completely.
===============================================================================
"""

import os
import sys
import numpy as np

base_dir = os.path.dirname(os.path.abspath(__file__))
ws_dir = os.path.abspath(os.path.join(base_dir, '..'))
if ws_dir not in sys.path:
    sys.path.insert(0, ws_dir)
if base_dir not in sys.path:
    sys.path.insert(0, base_dir)

from control_benchmarks.benchmark_runner import BenchmarkRunner
from control_benchmarks.trajectory_generator import TrajectoryGenerator
from control_benchmarks.current_model import OceanCurrentModel
from control_benchmarks.benchmark_logger_csv import BenchmarkLoggerCSV
from control_benchmarks.benchmark_metrics import BenchmarkMetrics


def run_exact_s1_v2():
    runner = BenchmarkRunner()
    
    scenario_id = 'S1_v2'
    t_span = 30.0
    dt = runner.dt  # 0.02 s
    n_intervals = int(round(t_span / dt))  # 1500
    n_points = n_intervals + 1  # 1501
    time_arr = np.linspace(0, t_span, n_points)
    
    eta_init = np.zeros(6, dtype=float)
    eta_target = np.array([2.0, 1.5, 2.5, 0.0, 0.0, np.deg2rad(30.0)], dtype=float)
    current_scenario = 'C0'
    
    ctrl_keys = ['pid', 'lqr', 'lqri', 'smc', 'mb_pid', 'proposed_ff_lqri']
    results = {}
    
    print("=" * 80)
    print("EXECUTING S1_v2: EXACT TIME GRID (1500 intervals, 1501 points, dt = 0.02s)")
    print("=" * 80)
    
    for key in ctrl_keys:
        ctrl_name = runner.CONTROLLER_NAMES[key]
        print(f"--> Simulating {key.upper():16s} ({ctrl_name})...", end=" ", flush=True)
        
        ctrl = runner.instantiate_controller(key)
        ctrl.reset()
        runner.actuator.reset()
        
        traj_gen = TrajectoryGenerator(
            mode='smooth_step', t_start=0.5, duration=6.0,
            eta_init=eta_init, eta_target=eta_target
        )
        current_model = OceanCurrentModel(scenario=current_scenario)
        logger = BenchmarkLoggerCSV(controller_name=ctrl_name, scenario_id=scenario_id)
        
        eta = eta_init.copy()
        nu = np.zeros(6, dtype=float)
        
        # 1500 integration steps
        for step_i in range(n_intervals):
            t = time_arr[step_i]
            eta_d, nu_d, nu_dot_d = traj_gen.get_reference(t, runner.plant)
            v_c_n, _ = current_model.get_inertial_current(t)
            tau_cmd, tau_raw, info = ctrl.compute(
                eta_d, nu_d, nu_dot_d, eta, nu, runner.plant, current_ned=None
            )
            f_cmd = runner.allocator.allocate(tau_cmd)
            f_act, f_sat, is_sat = runner.actuator.step(f_cmd)
            tau_act = runner.allocator.reconstruct_wrench(f_act)
            ctrl.update_anti_windup(tau_act, tau_cmd)
            
            logger.log_step(
                t=t, eta=eta, ref_eta=eta_d, nu=nu,
                tau_cmd=tau_cmd, tau_act=tau_act, f_act=f_act,
                current_ned=v_c_n, is_sat=is_sat,
                f_raw=f_cmd, f_sat=f_sat
            )
            
            eta, nu = runner.plant.step_rk4(
                eta=eta, nu=nu, tau=tau_act, dt=dt,
                ocean_current_model=current_model, t=t
            )
            
        # Terminal step at t = 30.00 s
        t_final = time_arr[n_intervals]
        eta_d, nu_d, nu_dot_d = traj_gen.get_reference(t_final, runner.plant)
        v_c_n, _ = current_model.get_inertial_current(t_final)
        tau_cmd, tau_raw, info = ctrl.compute(
            eta_d, nu_d, nu_dot_d, eta, nu, runner.plant, current_ned=None
        )
        f_cmd = runner.allocator.allocate(tau_cmd)
        f_act, f_sat, is_sat = runner.actuator.step(f_cmd)
        tau_act = runner.allocator.reconstruct_wrench(f_act)
        ctrl.update_anti_windup(tau_act, tau_cmd)
        
        logger.log_step(
            t=t_final, eta=eta, ref_eta=eta_d, nu=nu,
            tau_cmd=tau_cmd, tau_act=tau_act, f_act=f_act,
            current_ned=v_c_n, is_sat=is_sat,
            f_raw=f_cmd, f_sat=f_sat
        )
        
        csv_filename = f"{scenario_id}_{key}.csv"
        csv_path = os.path.join(runner.output_dir, csv_filename)
        logger.save_csv(csv_path)
        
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
        
        results[key] = {
            'metrics': metrics,
            'csv_path': csv_path
        }
        print("SUCCESS (Saved to CSV)")
        
    return results


if __name__ == "__main__":
    run_exact_s1_v2()
