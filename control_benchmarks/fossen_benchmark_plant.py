#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
FOSSEN BENCHMARK PLANT: 6-DOF BlueROV2 Heavy Mathematical Model
===============================================================================
Primary Source of Truth:
- Chu-Jou Wu (Flinders University, 2018), "6-DoF Modelling and Control of a
  Remotely Operated Vehicle"
- Thor I. Fossen (2021), "Handbook of Marine Craft Hydrodynamics and Motion Control"

Conventions:
- Coordinates: SNAME notation, Inertial North-East-Down (NED), Body-fixed Forward-Right-Down (FRD).
- State vectors:
    eta = [x, y, z, phi, theta, psi]^T (Position and Euler angles in NED)
    nu  = [u, v, w, p, q, r]^T         (Linear and angular velocities in BODY)
- Dynamic Equation:
    M_RB * nu_dot + C_RB(nu) * nu + M_A * nu_r_dot + C_A(nu_r) * nu_r + D(nu_r) * nu_r + g(eta) = tau
  Equivalent absolute acceleration form:
    (M_RB + M_A) * nu_dot = tau + M_A * nu_c_b_dot - C_RB(nu)*nu - C_A(nu_r)*nu_r - D(nu_r)*nu_r - g(eta)
- Numerical Integration: 4th-order Runge-Kutta (RK4), default dt = 0.02 s (50 Hz).
===============================================================================
"""

import numpy as np


def wrap_to_pi(angle):
    """Wrap angle to [-pi, pi)."""
    return (angle + np.pi) % (2.0 * np.pi) - np.pi


class FossenBenchmarkPlant:
    """Authoritative 6-DOF Fossen Mathematical Plant for BlueROV2 Heavy."""

    def __init__(self, dt=0.02):
        self.dt = dt

        # ---------------------------------------------------------------------
        # 1. Authoritative Physical & Rigid Body Parameters (Wu 2018 Table 5.1)
        # ---------------------------------------------------------------------
        self.m = 11.5          # Total mass [kg]
        self.W = 112.8         # Gravitational weight [N]
        self.B = 114.8         # Buoyancy force [N] (Net positive buoyancy +2.0 N)
        self.g_acc = self.W / self.m  # Equivalent gravity ~9.8087 m/s^2

        # Center of Gravity (CG) and Center of Buoyancy (CB) in SNAME FRD [m]
        self.r_g = np.array([0.0, 0.0, 0.02])  # z_g = 0.02 m below origin
        self.r_b = np.array([0.0, 0.0, 0.0])   # Origin at CB

        # Moments of Inertia [kg*m^2] (Products of inertia are zero)
        self.Ix = 0.16
        self.Iy = 0.16
        self.Iz = 0.16

        # ---------------------------------------------------------------------
        # 2. Hydrodynamic Added Mass Coefficients (Wu 2018 Table 5.2)
        # ---------------------------------------------------------------------
        self.X_udot = -5.5     # [kg]
        self.Y_vdot = -12.7    # [kg]
        self.Z_wdot = -14.57   # [kg]
        self.K_pdot = -0.12    # [kg*m^2]
        self.M_qdot = -0.12    # [kg*m^2]
        self.N_rdot = -0.12    # [kg*m^2]

        # ---------------------------------------------------------------------
        # 3. Hydrodynamic Damping Coefficients (Wu 2018 Table 5.3)
        # ---------------------------------------------------------------------
        # Linear damping coefficients [N*s/m, N*m*s/rad]
        self.Xu = -4.03
        self.Yv = -6.22
        self.Zw = -5.18
        self.Kp = -0.07
        self.Mq = -0.07
        self.Nr = -0.07

        # Quadratic damping coefficients [kg/m, kg*m^2]
        self.Xuu = -18.18
        self.Yvv = -21.66
        self.Zww = -36.99
        self.Kpp = -1.55
        self.Mqq = -1.55
        self.Nrr = -1.55

        # Precompute positive diagonal entries for damping calculation:
        # In Fossen LHS notation: + D(nu_r)*nu_r, where D_L_diag = -[Xu, Yv, Zw, Kp, Mq, Nr]
        self.D_L_diag = np.array([
            -self.Xu, -self.Yv, -self.Zw,
            -self.Kp, -self.Mq, -self.Nr
        ], dtype=float)

        self.D_NL_diag = np.array([
            -self.Xuu, -self.Yvv, -self.Zww,
            -self.Kpp, -self.Mqq, -self.Nrr
        ], dtype=float)

        # ---------------------------------------------------------------------
        # 4. Construct System Mass Matrices
        # ---------------------------------------------------------------------
        self.M_RB = self._build_m_rb()
        self.M_A = self._build_m_a()
        self.M = self.M_RB + self.M_A
        self.M_inv = np.linalg.inv(self.M)

        # Precompute Restoring Jacobian at Hover (phi=0, theta=0)
        self.G_rot_hover = self._build_hover_restoring_jacobian()

    # =========================================================================
    # Matrix Construction
    # =========================================================================
    def _build_m_rb(self):
        """Construct Rigid-Body Mass Matrix M_RB (Wu Eq. 4.39 / Fossen Eq. 3.44)."""
        zg = self.r_g[2]
        m = self.m
        M_rb = np.array([
            [m,     0.0,   0.0,   0.0,        m * zg,     0.0],
            [0.0,   m,     0.0,  -m * zg,     0.0,        0.0],
            [0.0,   0.0,   m,     0.0,        0.0,        0.0],
            [0.0,  -m * zg, 0.0,  self.Ix,    0.0,        0.0],
            [m * zg, 0.0,   0.0,  0.0,        self.Iy,    0.0],
            [0.0,   0.0,   0.0,   0.0,        0.0,        self.Iz]
        ], dtype=float)
        return M_rb

    def _build_m_a(self):
        """Construct Added Mass Matrix M_A (Wu Eq. 4.43 / Fossen Eq. 3.70)."""
        return -np.diag([
            self.X_udot, self.Y_vdot, self.Z_wdot,
            self.K_pdot, self.M_qdot, self.N_rdot
        ]).astype(float)

    def _build_hover_restoring_jacobian(self):
        """Jacobian d(g)/d(eta) evaluated at hover equilibrium (phi=0, theta=0)."""
        W = self.W
        B = self.B
        zg = self.r_g[2]

        # Partial derivatives:
        # dg1/dtheta = W - B
        # dg2/dphi   = -(W - B)
        # dg4/dphi   = zg * W
        # dg5/dtheta = zg * W
        G = np.zeros((6, 6), dtype=float)
        G[0, 4] = (W - B)
        G[1, 3] = -(W - B)
        G[3, 3] = zg * W
        G[4, 4] = zg * W
        return G

    # =========================================================================
    # Kinematics Transformations
    # =========================================================================
    @staticmethod
    def rotation_matrix(phi, theta, psi):
        """
        Rotation Matrix R_b^n(Theta) from BODY to NED frame (Wu Eq. 4.21).
        Euler sequence: z-y-x (yaw-pitch-roll).
        R_b^n = R_z(psi) * R_y(theta) * R_x(phi)
        """
        c_phi, s_phi = np.cos(phi), np.sin(phi)
        c_th, s_th   = np.cos(theta), np.sin(theta)
        c_psi, s_psi = np.cos(psi), np.sin(psi)

        R = np.array([
            [c_psi * c_th,  c_psi * s_th * s_phi - s_psi * c_phi,  c_psi * s_th * c_phi + s_psi * s_phi],
            [s_psi * c_th,  s_psi * s_th * s_phi + c_psi * c_phi,  s_psi * s_th * c_phi - c_psi * s_phi],
            [-s_th,         c_th * s_phi,                          c_th * c_phi]
        ], dtype=float)
        return R

    @staticmethod
    def angular_transformation(phi, theta):
        """
        Transformation matrix T_Theta(Theta) mapping angular velocity [p, q, r]^T
        in BODY to Euler angle rates [phi_dot, theta_dot, psi_dot]^T (Wu Eq. 4.23).
        """
        c_phi, s_phi = np.cos(phi), np.sin(phi)
        c_th = np.cos(theta)
        t_th = np.tan(theta)

        # Singularity protection at pitch = +- 90 deg
        if abs(c_th) < 1e-6:
            c_th = 1e-6 if c_th >= 0 else -1e-6

        T = np.array([
            [1.0,  s_phi * t_th,        c_phi * t_th],
            [0.0,  c_phi,              -s_phi],
            [0.0,  s_phi / c_th,        c_phi / c_th]
        ], dtype=float)
        return T

    def kinematics_jacobian(self, eta):
        """Full 6x6 Kinematics Jacobian J(eta) = diag(R_b^n, T_Theta) (Wu Eq. 4.25)."""
        phi, theta, psi = eta[3], eta[4], eta[5]
        R = self.rotation_matrix(phi, theta, psi)
        T = self.angular_transformation(phi, theta)

        J = np.zeros((6, 6), dtype=float)
        J[0:3, 0:3] = R
        J[3:6, 3:6] = T
        return J

    # =========================================================================
    # Hydrodynamics & Restoring Forces
    # =========================================================================
    def coriolis_rb(self, nu):
        """Rigid-Body Coriolis-Centripetal Matrix C_RB(nu) (Wu Eq. 4.40)."""
        u, v, w, p, q, r = nu
        m = self.m
        zg = self.r_g[2]
        Ix, Iy, Iz = self.Ix, self.Iy, self.Iz

        C_rb = np.array([
            [0.0,                 0.0,                 0.0,                 0.0,                 m * w,              -m * (v + zg * p)],
            [0.0,                 0.0,                 0.0,                -m * w,               0.0,                 m * (u - zg * q)],
            [0.0,                 0.0,                 0.0,                 m * (v + zg * p),   -m * (u - zg * q),    0.0],
            [0.0,                 m * w,              -m * (v + zg * p),    0.0,                 Iz * r,             -Iy * q],
            [-m * w,              0.0,                 m * (u - zg * q),   -Iz * r,              0.0,                 Ix * p],
            [m * (v + zg * p),   -m * (u - zg * q),    0.0,                 Iy * q,             -Ix * p,              0.0]
        ], dtype=float)
        return C_rb

    def coriolis_a(self, nu_r):
        """Added-Mass Coriolis-Centripetal Matrix C_A(nu_r) (Wu Eq. 4.44)."""
        u_r, v_r, w_r, p_r, q_r, r_r = nu_r

        a1 = -self.X_udot * u_r
        a2 = -self.Y_vdot * v_r
        a3 = -self.Z_wdot * w_r
        b1 = -self.K_pdot * p_r
        b2 = -self.M_qdot * q_r
        b3 = -self.N_rdot * r_r

        C_a = np.array([
            [0.0,   0.0,   0.0,   0.0,  -a3,    a2],
            [0.0,   0.0,   0.0,   a3,    0.0,  -a1],
            [0.0,   0.0,   0.0,  -a2,    a1,    0.0],
            [0.0,  -a3,    a2,    0.0,  -b3,    b2],
            [a3,    0.0,  -a1,    b3,    0.0,  -b1],
            [-a2,   a1,    0.0,  -b2,    b1,    0.0]
        ], dtype=float)
        return C_a

    def damping(self, nu_r):
        """Total Hydrodynamic Damping Matrix D(nu_r) = D_L + D_NL(|nu_r|) (Wu Eq. 4.48)."""
        d_diag = self.D_L_diag + self.D_NL_diag * np.abs(nu_r)
        return np.diag(d_diag)

    def restoring_forces(self, eta):
        """
        Hydrostatic restoring force/moment vector g(eta) (Wu Eq. 4.53 / Fossen Eq. 3.96).
        With CG at [0, 0, zg]^T and CB at [0, 0, 0]^T:
        At calm hover (phi=0, theta=0): g(eta) = [0, 0, -(W-B), 0, 0, 0]^T.
        Because B = 114.8 > W = 112.8, g[2] = +2.0 N (vehicle tends to float upwards;
        positive tau_z downwards holds hover equilibrium).
        """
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
        ], dtype=float)
        return g

    # =========================================================================
    # Relative Velocity Formulation & State Derivatives
    # =========================================================================
    def relative_velocity(self, nu, nu_c_b):
        """
        Calculate relative velocity vector nu_r = nu - nu_c_b.
        Irrotational current assumption: angular velocities are not affected by current,
        i.e. nu_c_b = [u_c^b, v_c^b, w_c^b, 0, 0, 0]^T.
        """
        if nu_c_b is None:
            return nu.copy()
        return nu - nu_c_b

    def dynamics(self, eta, nu, tau, nu_c_b=None, nu_c_b_dot=None):
        """
        Compute state derivatives [eta_dot, nu_dot] using Fossen's relative velocity formulation.
        
        Dynamic equation:
          (M_RB + M_A) * nu_dot = tau + M_A * nu_c_b_dot 
                                  - C_RB(nu) * nu 
                                  - C_A(nu_r) * nu_r 
                                  - D(nu_r) * nu_r 
                                  - g(eta)
        """
        if nu_c_b is None:
            nu_c_b = np.zeros(6, dtype=float)
        if nu_c_b_dot is None:
            nu_c_b_dot = np.zeros(6, dtype=float)

        nu_r = self.relative_velocity(nu, nu_c_b)

        # 1. Kinematics: eta_dot = J(eta) * nu
        J = self.kinematics_jacobian(eta)
        eta_dot = J @ nu

        # 2. Coriolis & Centripetal Forces
        c_rb_nu = self.coriolis_rb(nu) @ nu
        c_a_nu_r = self.coriolis_a(nu_r) @ nu_r

        # 3. Hydrodynamic Damping
        d_nu_r = self.damping(nu_r) @ nu_r

        # 4. Restoring Forces & Moments
        g_eta = self.restoring_forces(eta)

        # 5. Added-mass acceleration due to current variation
        added_mass_current = self.M_A @ nu_c_b_dot

        # Net generalized force
        tau_net = tau + added_mass_current - c_rb_nu - c_a_nu_r - d_nu_r - g_eta

        # Angular acceleration: nu_dot = M^-1 * tau_net
        nu_dot = self.M_inv @ tau_net

        return eta_dot, nu_dot

    # =========================================================================
    # Numerical Integration (RK4)
    # =========================================================================
    def step_rk4(self, eta, nu, tau, dt=None, ocean_current_model=None, t=0.0):
        """
        Execute one 4th-order Runge-Kutta numerical integration step.
        """
        if dt is None:
            dt = self.dt

        def eval_deriv(t_curr, eta_curr, nu_curr):
            if ocean_current_model is not None:
                nu_c_b, nu_c_b_dot, _ = ocean_current_model.get_current(t_curr, eta_curr, nu_curr)
            else:
                nu_c_b = np.zeros(6, dtype=float)
                nu_c_b_dot = np.zeros(6, dtype=float)
            return self.dynamics(eta_curr, nu_curr, tau, nu_c_b=nu_c_b, nu_c_b_dot=nu_c_b_dot)

        # Stage 1
        k1_eta, k1_nu = eval_deriv(t, eta, nu)

        # Stage 2
        eta_k2 = eta + 0.5 * dt * k1_eta
        eta_k2[5] = wrap_to_pi(eta_k2[5])
        nu_k2 = nu + 0.5 * dt * k1_nu
        k2_eta, k2_nu = eval_deriv(t + 0.5 * dt, eta_k2, nu_k2)

        # Stage 3
        eta_k3 = eta + 0.5 * dt * k2_eta
        eta_k3[5] = wrap_to_pi(eta_k3[5])
        nu_k3 = nu + 0.5 * dt * k2_nu
        k3_eta, k3_nu = eval_deriv(t + 0.5 * dt, eta_k3, nu_k3)

        # Stage 4
        eta_k4 = eta + dt * k3_eta
        eta_k4[5] = wrap_to_pi(eta_k4[5])
        nu_k4 = nu + dt * k3_nu
        k4_eta, k4_nu = eval_deriv(t + dt, eta_k4, nu_k4)

        # State updates
        eta_next = eta + (dt / 6.0) * (k1_eta + 2.0 * k2_eta + 2.0 * k3_eta + k4_eta)
        nu_next  = nu  + (dt / 6.0) * (k1_nu  + 2.0 * k2_nu  + 2.0 * k3_nu  + k4_nu)

        # Explicit angle wrapping on yaw
        eta_next[5] = wrap_to_pi(eta_next[5])

        return eta_next, nu_next
