#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Model Matematika 6-DOF BlueROV2 Heavy
Berdasarkan Tesis: Chu-Jou Wu (Flinders University, 2018)
"6-DoF Modelling and Control of a Remotely Operated Vehicle"
"""

import numpy as np

class BlueROV2HeavyModel:
    def __init__(self):
        # 1. Parameter Fisik & Benda Tegar (Table 5.1 Wu 2018)
        self.m = 11.5       # kg
        self.g = 9.81       # m/s^2
        self.W = self.m * self.g   # 112.8 N
        self.B = 114.8      # N (Net positive buoyancy 0.2 kg = 2.0 N)
        self.rho = 1000.0   # kg/m^3

        # Pusat Apung (CB) & Pusat Gravitasi (CG) dalam koordinat SNAME (z-down)
        self.r_b = np.array([0.0, 0.0, 0.0])
        self.r_g = np.array([0.0, 0.0, 0.02])  # z_g = 0.02 m (di bawah CB)

        # Momen Inersia (Table 5.1 Wu 2018)
        self.Ix = 0.16  # kg m^2
        self.Iy = 0.16  # kg m^2
        self.Iz = 0.16  # kg m^2

        # 2. Matriks Massa Benda Tegar M_RB (Equation 4.39)
        zg = self.r_g[2]
        self.M_RB = np.array([
            [self.m, 0.0,    0.0,    0.0,         self.m * zg, 0.0],
            [0.0,    self.m, 0.0,    -self.m * zg, 0.0,        0.0],
            [0.0,    0.0,    self.m, 0.0,         0.0,         0.0],
            [0.0,    -self.m * zg, 0.0, self.Ix,  0.0,         0.0],
            [self.m * zg, 0.0, 0.0,  0.0,         self.Iy,     0.0],
            [0.0,    0.0,    0.0,    0.0,         0.0,         self.Iz]
        ])

        # 3. Matriks Added Mass M_A (Table 5.2 & Equation 4.43)
        self.X_udot = -5.5
        self.Y_vdot = -12.7
        self.Z_wdot = -14.57
        self.K_pdot = -0.12
        self.M_qdot = -0.12
        self.N_rdot = -0.12

        self.M_A = -np.diag([
            self.X_udot, self.Y_vdot, self.Z_wdot,
            self.K_pdot, self.M_qdot, self.N_rdot
        ])

        # Total Inertia Matrix M = M_RB + M_A
        self.M = self.M_RB + self.M_A
        self.M_inv = np.linalg.inv(self.M)

        # 4. Koefisien Redaman Hidrodinamika (Table 5.3 & Equation 4.46-4.47)
        self.D_L_diag = np.array([4.03, 6.22, 5.18, 0.07, 0.07, 0.07])
        self.D_NL_diag = np.array([18.18, 21.66, 36.99, 1.55, 1.55, 1.55])

        # 5. Matriks Alokasi Thruster (Equation 4.62)
        # 8 Thruster T200 (4 horizontal 45 deg, 4 vertikal)
        self.T = np.array([
            [ 0.707,  0.707, -0.707, -0.707,  0.000,  0.000,  0.000,  0.000],
            [-0.707,  0.707, -0.707,  0.707,  0.000,  0.000,  0.000,  0.000],
            [ 0.000,  0.000,  0.000,  0.000, -1.000,  1.000,  1.000, -1.000],
            [ 0.060, -0.060,  0.060, -0.060, -0.218, -0.218,  0.218,  0.218],
            [ 0.060,  0.060, -0.060, -0.060,  0.120, -0.120,  0.120, -0.120],
            [-0.1888, 0.1888, 0.1888, -0.1888, 0.000,  0.000,  0.000,  0.000]
        ])

        # Moore-Penrose Pseudo-Inverse T^+ = T^T (T T^T)^-1 (Equation 4.64)
        self.T_pinv = np.linalg.pinv(self.T)
        self.max_thrust = 40.0  # Newton per thruster (Equation 5.20)

    def rotation_matrix(self, phi, theta, psi):
        """Matriks Rotasi R_b^n(Theta) dari Body ke NED (Equation 4.21)"""
        c_phi, s_phi = np.cos(phi), np.sin(phi)
        c_th, s_th   = np.cos(theta), np.sin(theta)
        c_psi, s_psi = np.cos(psi), np.sin(psi)

        R = np.array([
            [c_psi * c_th, -s_psi * c_phi + c_psi * s_th * s_phi,  s_psi * s_phi + c_psi * c_phi * s_th],
            [s_psi * c_th,  c_psi * c_phi + s_phi * s_th * s_psi, -c_psi * s_phi + s_th * s_psi * c_phi],
            [-s_th,         c_th * s_phi,                          c_th * c_phi]
        ])
        return R

    def angular_transformation(self, phi, theta):
        """Matriks Transformasi Kecepatan Sudut T_Theta(Theta) (Equation 4.23)"""
        c_phi, s_phi = np.cos(phi), np.sin(phi)
        c_th = np.cos(theta)
        t_th = np.tan(theta)

        if abs(c_th) < 1e-5:
            c_th = 1e-5  # Pencegah singularitas pitch 90 derajat

        T = np.array([
            [1.0, s_phi * t_th,        c_phi * t_th],
            [0.0, c_phi,               -s_phi],
            [0.0, s_phi / c_th,        c_phi / c_th]
        ])
        return T

    def kinematics_jacobian(self, eta):
        """Jacobian Kinematika J(eta) berukuran 6x6 (Equation 4.25)"""
        phi, theta, psi = eta[3], eta[4], eta[5]
        R = self.rotation_matrix(phi, theta, psi)
        T = self.angular_transformation(phi, theta)
        J = np.zeros((6, 6))
        J[0:3, 0:3] = R
        J[3:6, 3:6] = T
        return J

    def coriolis_matrix(self, nu):
        """Matriks Coriolis C(nu) = C_RB(nu) + C_A(nu) (Equation 4.40 & 4.44)"""
        u, v, w, p, q, r = nu

        # C_RB (Equation 4.40)
        m = self.m
        zg = self.r_g[2]
        Ix, Iy, Iz = self.Ix, self.Iy, self.Iz

        C_RB = np.array([
            [0.0,      0.0,       0.0,       0.0,                 m * w,             -m * (v + zg * p)],
            [0.0,      0.0,       0.0,      -m * w,               0.0,                m * (u - zg * q)],
            [0.0,      0.0,       0.0,       m * (v + zg * p),   -m * (u - zg * q),   0.0],
            [0.0,      m * w,    -m * (v + zg * p), 0.0,          Iz * r,            -Iy * q],
            [-m * w,   0.0,       m * (u - zg * q), -Iz * r,      0.0,                Ix * p],
            [m * (v + zg * p), -m * (u - zg * q), 0.0, Iy * q,   -Ix * p,             0.0]
        ])

        # C_A (Equation 4.44)
        a1 = -self.X_udot * u
        a2 = -self.Y_vdot * v
        a3 = -self.Z_wdot * w
        b1 = -self.K_pdot * p
        b2 = -self.M_qdot * q
        b3 = -self.N_rdot * r

        C_A = np.array([
            [0.0,  0.0,  0.0,  0.0, -a3,   a2],
            [0.0,  0.0,  0.0,  a3,   0.0, -a1],
            [0.0,  0.0,  0.0, -a2,   a1,   0.0],
            [0.0, -a3,   a2,   0.0, -b3,   b2],
            [a3,   0.0, -a1,   b3,   0.0, -b1],
            [-a2,  a1,   0.0, -b2,   b1,   0.0]
        ])

        return C_RB + C_A

    def damping_matrix(self, nu_r):
        """Matriks Redaman Non-Linear D(nu_r) (Equation 4.48)"""
        D = np.diag(self.D_L_diag + self.D_NL_diag * np.abs(nu_r))
        return D

    def restoring_forces(self, eta):
        """Vektor Gaya & Momen Pemulih g(eta) (Equation 4.53)"""
        phi, theta = eta[3], eta[4]
        W, B = self.W, self.B
        zg = self.r_g[2]

        c_th, s_th = np.cos(theta), np.sin(theta)
        c_phi, s_phi = np.cos(phi), np.sin(phi)

        g = np.array([
            (W - B) * s_th,
            -(W - B) * c_th * s_phi,
            -(W - B) * c_th * c_phi,
            zg * W * c_th * s_phi,
            zg * W * s_th,
            0.0
        ])
        return g

    def allocate_thrust(self, tau):
        """Alokasi Gaya tau (6-DOF) ke 8 Motor Thruster F (Equation 4.65)"""
        f_thrusters = self.T_pinv @ tau
        # Saturasi aktuator T200 (+-40 N per motor)
        f_clamped = np.clip(f_thrusters, -self.max_thrust, self.max_thrust)
        tau_actual = self.T @ f_clamped
        return f_clamped, tau_actual

    def dynamics(self, eta, nu, tau, current_ned=np.zeros(3)):
        """
        Persamaan Diferensial Dinamika Fossen 6-DOF:
        M \dot{nu} + C(nu_r)nu_r + D(nu_r)nu_r + g(eta) = tau
        """
        # Kecepatan arus air di kerangka bodi
        R_nb = self.rotation_matrix(eta[3], eta[4], eta[5]).T  # NED to Body
        v_c_body = R_nb @ current_ned
        nu_c = np.zeros(6)
        nu_c[0:3] = v_c_body
        nu_r = nu - nu_c  # Kecepatan relatif terhadap fluida

        # Hitung komponen gaya Fossen
        C = self.coriolis_matrix(nu_r)
        D = self.damping_matrix(nu_r)
        g = self.restoring_forces(eta)

        # Percepatan \dot{nu} = M^-1 * (tau - C*nu_r - D*nu_r - g)
        nu_dot = self.M_inv @ (tau - C @ nu_r - D @ nu_r - g)

        # Kinematika \dot{eta} = J(eta) * nu
        J = self.kinematics_jacobian(eta)
        eta_dot = J @ nu

        return eta_dot, nu_dot
