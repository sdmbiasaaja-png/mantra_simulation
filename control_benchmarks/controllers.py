#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Arsitektur Algoritma Sistem Kendali MANTRA ROV (BlueROV2 Heavy)
Mencakup:
1. Classical SISO Decoupled PID (Table 6.1 Wu 2018)
2. Nonlinear Model-Based PID (Equation 6.11 Wu 2018)
3. Optimal State-Space LQR (Linear Quadratic Regulator)
4. Sliding Mode Controller (SMC dengan boundary layer chattering-free)
5. L1 Adaptive Disturbance Observer
"""

import numpy as np
from scipy.linalg import solve_continuous_are

class LinearConventionalPID:
    """
    Classical Decoupled 6-DOF PID Controller
    Berdasarkan Chu-Jou Wu (2018) Bab 6.1.1 & Table 6.1 (Page 56)
    """
    def __init__(self, dt=0.02):
        self.dt = dt
        # Tuning Gain Ziegler-Nichols (Table 6.1 Wu 2018)
        self.Kp = np.array([3.0, 3.0, 3.0, 4.0, 4.0, 2.0])
        self.Ki = np.array([0.2, 0.2, 0.2, 0.3, 0.3, 0.1])
        self.Kd = np.array([2.5, 2.5, 0.5, 0.5, 1.0, 0.5])

        self.integral_error = np.zeros(6)
        self.prev_error_b = np.zeros(6)
        self.integral_limit = np.array([15.0, 15.0, 15.0, 5.0, 5.0, 5.0])

    def reset(self):
        self.integral_error = np.zeros(6)
        self.prev_error_b = np.zeros(6)

    def compute(self, eta_d, eta, model):
        """
        tau_PID = K_P e^b + K_I \int e^b dt + K_D d(e^b)/dt
        e^b = J^T(eta) (eta_d - eta) [Equation 6.3]
        """
        # Error posisi di inersial {n}
        error_n = np.zeros(6)
        error_n[0:3] = eta_d[0:3] - eta[0:3]
        # Circular unwrap untuk sudut Euler [-pi, pi]
        for i in range(3, 6):
            diff = eta_d[i] - eta[i]
            error_n[i] = (diff + np.pi) % (2.0 * np.pi) - np.pi

        # Transformasi error ke kerangka bodi {b}
        R_nb = model.rotation_matrix(eta[3], eta[4], eta[5]).T  # NED to Body
        T_nb = model.angular_transformation(eta[3], eta[4]).T

        error_b = np.zeros(6)
        error_b[0:3] = R_nb @ error_n[0:3]
        error_b[3:6] = T_nb @ error_n[3:6]

        # Integrator dengan Anti-Windup Clamping
        self.integral_error += error_b * self.dt
        self.integral_error = np.clip(self.integral_error, -self.integral_limit, self.integral_limit)

        # Derivative error
        d_error_b = (error_b - self.prev_error_b) / self.dt
        self.prev_error_b = error_b.copy()

        # Hukum Kendali PID (Equation 6.2)
        tau = self.Kp * error_b + self.Ki * self.integral_error + self.Kd * d_error_b
        return tau, error_b


class NonlinearModelBasedPID:
    """
    Nonlinear Model-Based PID Controller
    Berdasarkan Chu-Jou Wu (2018) Bab 6.1.2, Equation 6.9 & 6.11, Table 6.2 (Page 60)
    """
    def __init__(self, dt=0.02):
        self.dt = dt
        # Tuning Gain Model-Based (Table 6.2 Wu 2018)
        self.Kp = np.array([1.0, 1.0, 1.2, 0.3, 0.3, 0.3])
        self.Ki = np.array([0.001, 0.001, 0.001, 0.001, 0.001, 0.001])
        self.Kd = np.array([0.0, 0.0, 0.0, 0.3, 0.3, 0.3])
        self.Lambda = np.array([0.6, 0.6, 0.6, 0.6, 0.6, 0.6])  # Control bandwidth

        self.integral_error = np.zeros(6)
        self.prev_error_b = np.zeros(6)

    def reset(self):
        self.integral_error = np.zeros(6)
        self.prev_error_b = np.zeros(6)

    def compute(self, eta_d, nu_d, nu_d_dot, eta, nu, model, current_ned=np.zeros(3)):
        """
        tau = tau_M (Gaya Prediktif Model Fossen) + tau_PID (Koreksi Residual)
        Equation 6.11:
        tau = M(nu_d_dot + Lambda(nu_d - nu)) + C_RB(nu)nu + C_A(nu_w)nu_w
              + D(nu_w)(nu_d + Lambda e^b - nu_c) + g(eta) + K_P e^b + K_I \int e^b + K_D d(e^b)/dt
        """
        # 1. Error tracking di body frame
        R_nb = model.rotation_matrix(eta[3], eta[4], eta[5]).T
        T_nb = model.angular_transformation(eta[3], eta[4]).T

        error_n = np.zeros(6)
        error_n[0:3] = eta_d[0:3] - eta[0:3]
        for i in range(3, 6):
            diff = eta_d[i] - eta[i]
            error_n[i] = (diff + np.pi) % (2.0 * np.pi) - np.pi

        error_b = np.zeros(6)
        error_b[0:3] = R_nb @ error_n[0:3]
        error_b[3:6] = T_nb @ error_n[3:6]

        # 2. Virtual Reference Trajectory (Equation 6.4 - 6.6)
        nu_r = nu_d + self.Lambda * error_b
        nu_r_dot = nu_d_dot + self.Lambda * (nu_d - nu)

        # Efek arus air relatif
        v_c_body = R_nb @ current_ned
        nu_c = np.zeros(6)
        nu_c[0:3] = v_c_body
        nu_w = nu - nu_c
        nu_wr = nu_r - nu_c

        # 3. Gaya Prediktif Model Matematika Fossen tau_M (Equation 6.9)
        C = model.coriolis_matrix(nu_w)
        D = model.damping_matrix(nu_w)
        g = model.restoring_forces(eta)
        tau_M = model.M @ nu_r_dot + C @ nu_w + D @ nu_wr + g

        # 4. Koreksi Residual PID (Equation 6.2 & 6.10)
        self.integral_error += error_b * self.dt
        d_error_b = (error_b - self.prev_error_b) / self.dt
        self.prev_error_b = error_b.copy()

        tau_PID = self.Kp * error_b + self.Ki * self.integral_error + self.Kd * d_error_b

        # Total control law
        tau = tau_M + tau_PID
        return tau, error_b, tau_M, tau_PID


class OptimalLQRController:
    """
    Optimal Linear Quadratic Regulator (LQR)
    Berdasarkan Pemodelan State-Space Linier MIMO
    Mencari K optimal yang meminimalkan J = \int (x^T Q x + u^T R u) dt
    """
    def __init__(self, model, dt=0.02):
        self.dt = dt
        self.model = model
        self.n_states = 12  # x = [e_pos_b (3), e_rot_b (3), nu (6)]
        self.n_inputs = 6   # u = tau (6-DOF generalized force)

        # 1. Linearize system matrix A around equilibrium (nu=0, phi=0, theta=0)
        # \dot{x} = A x + B u
        self.A = np.zeros((12, 12))
        # \dot{e_b} = -nu (pada kecepatan rendah)
        self.A[0:6, 6:12] = -np.eye(6)

        # Pemulih linier hidrostatik terhadap roll dan pitch
        # d(g)/d(phi) dan d(g)/d(theta)
        W, zg = model.W, model.r_g[2]
        G_rot = np.zeros((6, 6))
        G_rot[3, 3] = zg * W  # Roll stiffness
        G_rot[4, 4] = zg * W  # Pitch stiffness

        # \dot{nu} = -M^-1 * G_rot * e_rot - M^-1 * D_L * nu
        self.A[6:12, 0:6] = -model.M_inv @ G_rot
        self.A[6:12, 6:12] = -model.M_inv @ np.diag(model.D_L_diag)

        # Matriks B: \dot{nu} = M^-1 * tau
        self.B = np.zeros((12, 6))
        self.B[6:12, 0:6] = model.M_inv

        # 2. Matriks Bobot Penalti Q dan R
        # Q menghukum deviasi posisi dan kecepatan
        q_pos = [80.0, 80.0, 120.0]       # Surge, Sway, Heave (kedalaman dihukum tinggi)
        q_rot = [50.0, 50.0, 90.0]        # Roll, Pitch, Yaw
        q_vel = [10.0, 10.0, 15.0, 5.0, 5.0, 10.0] # Linear & Angular rates
        self.Q = np.diag(q_pos + q_rot + q_vel)

        # R menghukum pemakaian energi motor (efisiensi baterai)
        self.R = np.diag([0.05, 0.05, 0.04, 0.1, 0.1, 0.05])

        # 3. Selesaikan Algebraic Riccati Equation (ARE): A^T P + P A - P B R^-1 B^T P + Q = 0
        try:
            self.P = solve_continuous_are(self.A, self.B, self.Q, self.R)
            self.K = np.linalg.inv(self.R) @ self.B.T @ self.P
            self.is_valid = True
        except Exception as e:
            print(f"[LQR WARNING] Gagal menyelesaikan ARE: {e}. Menggunakan gain fallback.")
            self.K = np.zeros((6, 12))
            self.is_valid = False

    def compute(self, eta_d, eta, nu, model):
        """u = -K * x"""
        # State x = [e_pos_b, e_rot_b, nu]
        R_nb = model.rotation_matrix(eta[3], eta[4], eta[5]).T
        T_nb = model.angular_transformation(eta[3], eta[4]).T

        error_n = np.zeros(6)
        error_n[0:3] = eta_d[0:3] - eta[0:3]
        for i in range(3, 6):
            diff = eta_d[i] - eta[i]
            error_n[i] = (diff + np.pi) % (2.0 * np.pi) - np.pi

        error_b = np.zeros(6)
        error_b[0:3] = R_nb @ error_n[0:3]
        error_b[3:6] = T_nb @ error_n[3:6]

        x_state = np.hstack([-error_b, nu])  # x = [e, nu]
        tau_lqr = -self.K @ x_state

        # Kompensasi gaya apung statis netto (feed-forward)
        g_static = model.restoring_forces(eta)
        tau = tau_lqr + g_static
        return tau, error_b


class SlidingModeController:
    """
    Sliding Mode Control (SMC) Chattering-Free
    Menggunakan fungsi saturasi sat(s/phi) untuk mengeliminasi chattering
    """
    def __init__(self, model, dt=0.02):
        self.dt = dt
        self.model = model
        self.Lambda = np.diag([1.2, 1.2, 1.5, 2.0, 2.0, 1.5])
        self.K_smc = np.diag([25.0, 25.0, 35.0, 8.0, 8.0, 15.0])
        self.phi_boundary = np.array([0.15, 0.15, 0.15, 0.10, 0.10, 0.10]) # Boundary layer

    def compute(self, eta_d, nu_d, eta, nu, model):
        # 1. Error tracking di body
        R_nb = model.rotation_matrix(eta[3], eta[4], eta[5]).T
        T_nb = model.angular_transformation(eta[3], eta[4]).T

        error_n = np.zeros(6)
        error_n[0:3] = eta_d[0:3] - eta[0:3]
        for i in range(3, 6):
            diff = eta_d[i] - eta[i]
            error_n[i] = (diff + np.pi) % (2.0 * np.pi) - np.pi

        error_b = np.zeros(6)
        error_b[0:3] = R_nb @ error_n[0:3]
        error_b[3:6] = T_nb @ error_n[3:6]

        e_dot = nu_d - nu

        # 2. Sliding surface s = e_dot + Lambda * error_b
        s = e_dot + self.Lambda @ error_b

        # 3. Equivalent control tau_eq (kompensasi model)
        C = model.coriolis_matrix(nu)
        D = model.damping_matrix(nu)
        g = model.restoring_forces(eta)
        tau_eq = C @ nu + D @ nu + g + model.M @ (self.Lambda @ e_dot)

        # 4. Discontinuous control term dengan batas boundary layer (mencegah chattering)
        sat_s = np.clip(s / self.phi_boundary, -1.0, 1.0)
        tau_reach = self.K_smc @ sat_s

        tau = tau_eq + tau_reach
        return tau, error_b, s
