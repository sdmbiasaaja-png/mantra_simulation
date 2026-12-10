#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
RANKING & MULTI-OBJECTIVE TRADE-OFF ANALYSIS
===============================================================================
Provides rigorous multi-criteria decision analysis across all benchmark controllers:
1. Individual KPI Rankings: Unbiased per-metric performance breakdown
2. Pareto Frontier Identification: Non-dominated solutions on Tracking vs Effort trade-off
3. Normalized Overall Performance Index (NOPI): Min-max normalized composite score
4. Weight Sensitivity Analysis: Evaluates ranking stability across objective preferences
===============================================================================
"""

import numpy as np


class RankingAnalysis:
    """Multi-Criteria Controller Ranking & Trade-off Analyzer."""

    METRIC_KEYS = [
        ('position_3d_rmse', '3D Pos RMSE [m]', True),               # lower is better
        ('position_3d_mae', '3D Pos MAE [m]', True),
        ('position_3d_max', '3D Max Error [m]', True),
        ('control_effort_index', 'Control Effort Index [N^2*s]', True),
        ('rms_thrust', 'RMS Thrust [N]', True),
        ('max_thrust', 'Max Peak Thrust [N]', True),
        ('rms_slew_rate', 'RMS Slew Rate [N/s]', True),
        ('saturation_ratio', 'Saturation Ratio [-]', True)
    ]

    @classmethod
    def extract_kpi_table(cls, results_dict):
        """
        Extract flat dictionary of KPIs per controller.
        results_dict: {ctrl_key: sim_result_dict}
        """
        table = {}
        for key, res in results_dict.items():
            if not res.get('success', False):
                continue
            m = res['metrics']
            table[key] = {
                'name': res['controller_name'],
                'position_3d_rmse': m['position_3d_rmse'],
                'position_3d_mae': m['position_3d_mae'],
                'position_3d_max': m['position_3d_max'],
                'control_effort_index': m['actuator']['control_effort_index'],
                'rms_thrust': m['actuator']['rms_thrust'],
                'max_thrust': m['actuator']['max_thrust'],
                'rms_slew_rate': m['actuator']['rms_slew_rate'],
                'saturation_ratio': m['actuator']['saturation_ratio'],
                'yaw_rmse_deg': np.rad2deg(m['tracking_by_dof']['yaw']['rmse'])
            }
        return table

    @classmethod
    def compute_individual_rankings(cls, kpi_table):
        """Rank controllers (1 = best) for each individual KPI."""
        ctrl_keys = list(kpi_table.keys())
        rankings = {k: {} for k in ctrl_keys}

        for metric, label, lower_is_better in cls.METRIC_KEYS:
            values = [(k, kpi_table[k][metric]) for k in ctrl_keys]
            values.sort(key=lambda x: x[1], reverse=not lower_is_better)

            for rank_idx, (k, val) in enumerate(values):
                rankings[k][metric] = rank_idx + 1

        return rankings

    @classmethod
    def compute_pareto_frontier(cls, kpi_table, obj1='position_3d_rmse', obj2='control_effort_index'):
        """
        Identify Pareto-optimal controllers minimizing obj1 and obj2.
        Returns:
            pareto_controllers: list of controller keys on the Pareto front.
        """
        ctrl_keys = list(kpi_table.keys())
        points = [(k, kpi_table[k][obj1], kpi_table[k][obj2]) for k in ctrl_keys]

        pareto = []
        for i, (k1, x1, y1) in enumerate(points):
            dominated = False
            for j, (k2, x2, y2) in enumerate(points):
                if i != j:
                    if (x2 <= x1 and y2 <= y1) and (x2 < x1 or y2 < y1):
                        dominated = True
                        break
            if not dominated:
                pareto.append(k1)

        return pareto

    @classmethod
    def compute_normalized_performance_index(cls, kpi_table, w_tracking=0.5, w_effort=0.5):
        """
        Compute Normalized Overall Performance Index (NOPI).
        Lower is better (0.0 = ideal minimum across all objectives).
        """
        ctrl_keys = list(kpi_table.keys())
        if not ctrl_keys:
            return {}

        tracking_metrics = ['position_3d_rmse', 'position_3d_mae', 'position_3d_max']
        effort_metrics = ['control_effort_index', 'rms_thrust', 'max_thrust', 'rms_slew_rate', 'saturation_ratio']

        # Normalize metrics to [0, 1]
        norm_scores = {k: {'tracking': 0.0, 'effort': 0.0} for k in ctrl_keys}

        for m_list, category in [(tracking_metrics, 'tracking'), (effort_metrics, 'effort')]:
            for m in m_list:
                vals = [kpi_table[k][m] for k in ctrl_keys]
                v_min, v_max = min(vals), max(vals)
                spread = v_max - v_min if abs(v_max - v_min) > 1e-9 else 1.0
                for k in ctrl_keys:
                    norm_val = (kpi_table[k][m] - v_min) / spread
                    norm_scores[k][category] += norm_val / len(m_list)

        # Composite score
        composite = {}
        for k in ctrl_keys:
            score = w_tracking * norm_scores[k]['tracking'] + w_effort * norm_scores[k]['effort']
            composite[k] = {
                'tracking_score': float(norm_scores[k]['tracking']),
                'effort_score': float(norm_scores[k]['effort']),
                'composite_index': float(score)
            }

        return composite

    @classmethod
    def run_sensitivity_analysis(cls, kpi_table):
        """
        Sweep tracking weight from 0.1 to 0.9 and observe ranking shifts.
        """
        weights = np.linspace(0.1, 0.9, 9)
        sensitivity = {round(w, 2): {} for w in weights}

        for w_track in weights:
            w_eff = 1.0 - w_track
            scores = cls.compute_normalized_performance_index(kpi_table, w_tracking=w_track, w_effort=w_eff)
            ranked = sorted(scores.items(), key=lambda x: x[1]['composite_index'])
            sensitivity[round(w_track, 2)] = [r[0] for r in ranked]

        return sensitivity
