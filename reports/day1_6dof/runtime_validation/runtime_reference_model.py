#!/usr/bin/env python3
"""
MANTRA ROV - Independent 6-DOF Fossen Reference Model
File: reports/day1_6dof/runtime_validation/runtime_reference_model.py

Implements full 6-DOF nonlinear equations of motion based on Thor I. Fossen:
    M * nu_dot + C(nu)*nu + D(nu)*nu + g(eta) = tau
    eta_dot = J(eta) * nu

Reference Frames:
    Body Frame: FRD (Forward-Right-Down)
    Inertial Frame: NED (North-East-Down)
    Conversion methods provided for Gazebo World ENU and Body FLU.
"""

import math
import numpy as np


def skew(v):
    """3x3 skew-symmetric matrix S(v) such that S(v)*w = v x w."""
    v = np.asarray(v, dtype=float).flatten()
    return np.array([
        [0.0, -v[2], v[1]],
        [v[2], 0.0, -v[0]],
        [-v[1], v[0], 0.0]
    ], dtype=float)


def euler_to_rot_matrix(phi, theta, psi):
    """
    Computes body-to-inertial rotation matrix R_b^n (Euler ZYX convention).
    Vector in body frame v_b rotates to inertial v_n via v_n = R_b^n * v_b.
    """
    c_p, s_p = math.cos(phi), math.sin(phi)
    c_t, s_t = math.cos(theta), math.sin(theta)
    c_s, s_s = math.cos(psi), math.sin(psi)

    return np.array([
        [c_s * c_t, -s_s * c_p + c_s * s_t * s_p,  s_s * s_p + c_s * s_t * c_p],
        [s_s * c_t,  c_s * c_p + s_s * s_t * s_p, -c_s * s_p + s_s * s_t * c_p],
        [-s_t,       c_t * s_p,                   c_t * c_p]
    ], dtype=float)


def euler_angvel_transform(phi, theta):
    """
    Transformation matrix T_Theta relating body angular rates [p, q, r] to Euler rates [phi_dot, theta_dot, psi_dot].
    """
    c_p, s_p = math.cos(phi), math.sin(phi)
    c_t, s_t = math.cos(theta), math.sin(theta)
    if abs(c_t) < 1e-6:
        c_t = 1e-6 if c_t >= 0 else -1e-6

    return np.array([
        [1.0, s_p * s_t / c_t, c_p * s_t / c_t],
        [0.0, c_p,             -s_p],
        [0.0, s_p / c_t,       c_p / c_t]
    ], dtype=float)


class Fossen6DOFModel:
    """
    Rigorous 6-DOF Hydrodynamic Model for BlueROV2 Heavy.
    """
    def __init__(self,
                 mass=13.0,
                 r_G=(0.0, 0.0, -0.011),
                 r_B=(0.0, 0.0, -0.060),
                 I_G=(0.26, 0.23, 0.37),
                 added_mass_lin=(0.0, 0.0, 0.0),
                 added_mass_rot=(-0.2, -0.2, -0.2),
                 damping_lin=(4.0, 8.0, 12.0, 2.5, 2.5, 3.0),
                 damping_quad=(58.42, 55.137, 124.818, 10.0, 10.0, 15.0),
                 water_density=1000.0,
                 collision_box=(0.457, 0.575, 0.051),
                 gravity=9.80665):
        self.m = float(mass)
        self.r_G = np.array(r_G, dtype=float)  # in FRD (z is down, so -0.011 is up)
        self.r_B = np.array(r_B, dtype=float)  # in FRD (z is down, so -0.060 is up)
        self.rho = float(water_density)
        self.g = float(gravity)

        # Displaced volume and forces
        self.vol = collision_box[0] * collision_box[1] * collision_box[2]
        self.m_disp = self.rho * self.vol
        self.W = self.m * self.g
        self.B = self.m_disp * self.g

        # Rigid body inertia about CG
        self.I_G = np.diag(I_G)
        # Parallel Axis Theorem for inertia about origin O in FRD
        self.I_O = self.I_G + self.m * (np.dot(self.r_G, self.r_G) * np.eye(3) - np.outer(self.r_G, self.r_G))
        self.S_rG = skew(self.r_G)

        # Rigid Body Mass Matrix M_RB
        self.M_RB = np.zeros((6, 6), dtype=float)
        self.M_RB[0:3, 0:3] = self.m * np.eye(3)
        self.M_RB[0:3, 3:6] = -self.m * self.S_rG
        self.M_RB[3:6, 0:3] = self.m * self.S_rG
        self.M_RB[3:6, 3:6] = self.I_O

        # Added Mass Matrix M_A
        # Fossen convention: M_A = - diag(X_udot, Y_vdot, Z_wdot, K_pdot, M_qdot, N_rdot)
        ma_diag = [
            -added_mass_lin[0],
            -added_mass_lin[1],
            -added_mass_lin[2],
            -added_mass_rot[0],
            -added_mass_rot[1],
            -added_mass_rot[2]
        ]
        self.M_A = np.diag(ma_diag)

        # Total Mass Matrix M
        self.M = self.M_RB + self.M_A

        # Damping parameters
        self.D_lin = np.diag(damping_lin)
        self.d_quad_coeffs = np.array(damping_quad, dtype=float)

    def coriolis_rb(self, nu):
        """Computes skew-symmetric rigid-body Coriolis matrix C_RB(nu)."""
        nu1 = nu[0:3]
        nu2 = nu[3:6]
        p_lin = self.m * (nu1 - np.dot(self.S_rG, nu2))
        p_ang = self.m * np.dot(self.S_rG, nu1) + np.dot(self.I_O, nu2)

        C = np.zeros((6, 6), dtype=float)
        C[0:3, 3:6] = -skew(p_lin)
        C[3:6, 0:3] = -skew(p_lin)
        C[3:6, 3:6] = -skew(p_ang)
        return C

    def coriolis_a(self, nu):
        """Computes skew-symmetric added mass Coriolis matrix C_A(nu)."""
        nu1 = nu[0:3]
        nu2 = nu[3:6]
        a1 = self.M_A[0:3, 0:3]
        a2 = self.M_A[3:6, 3:6]
        p_lin = np.dot(a1, nu1)
        p_ang = np.dot(a2, nu2)

        C = np.zeros((6, 6), dtype=float)
        C[0:3, 3:6] = -skew(p_lin)
        C[3:6, 0:3] = -skew(p_lin)
        C[3:6, 3:6] = -skew(p_ang)
        return C

    def coriolis(self, nu):
        return self.coriolis_rb(nu) + self.coriolis_a(nu)

    def damping(self, nu):
        """Computes total damping matrix D(nu) = D_lin + D_quad(nu)."""
        d_quad = np.diag(self.d_quad_coeffs * np.abs(nu))
        return self.D_lin + d_quad

    def restoring_forces(self, eta):
        """
        Computes gravitational & buoyancy restoring force vector g(eta) in FRD.
        eta = [x, y, z, phi, theta, psi]
        """
        phi = eta[3]
        theta = eta[4]
        c_th = math.cos(theta)
        s_th = math.sin(theta)
        c_ph = math.cos(phi)
        s_ph = math.sin(phi)

        z_G = self.r_G[2]
        z_B = self.r_B[2]
        arm_G_B = z_G * self.W - z_B * self.B

        g_vec = np.zeros(6, dtype=float)
        g_vec[0] = (self.W - self.B) * s_th
        g_vec[1] = -(self.W - self.B) * c_th * s_ph
        g_vec[2] = -(self.W - self.B) * c_th * c_ph
        g_vec[3] = arm_G_B * c_th * s_ph
        g_vec[4] = arm_G_B * s_th
        g_vec[5] = 0.0
        return g_vec

    def kinematics(self, eta, nu):
        """Computes eta_dot = J(eta) * nu."""
        phi, theta, psi = eta[3], eta[4], eta[5]
        R_b_n = euler_to_rot_matrix(phi, theta, psi)
        T_ang = euler_angvel_transform(phi, theta)

        p_dot = np.dot(R_b_n, nu[0:3])
        rpy_dot = np.dot(T_ang, nu[3:6])
        return np.concatenate([p_dot, rpy_dot])

    def forward_dynamics(self, eta, nu, tau):
        """
        Computes accelerations nu_dot and rates eta_dot from equation of motion:
            nu_dot = M^-1 * (tau - C(nu)*nu - D(nu)*nu - g(eta))
        """
        C_nu = self.coriolis(nu)
        D_nu = self.damping(nu)
        g_eta = self.restoring_forces(eta)

        f_internal = np.dot(C_nu, nu) + np.dot(D_nu, nu) + g_eta
        f_net = tau - f_internal
        nu_dot = np.linalg.solve(self.M, f_net)
        eta_dot = self.kinematics(eta, nu)
        return eta_dot, nu_dot

    def step_rk4(self, eta, nu, tau, dt):
        """
        Integrates state [eta, nu] forward by dt using Runge-Kutta 4th order.
        """
        # k1
        k1_eta, k1_nu = self.forward_dynamics(eta, nu, tau)

        # k2
        eta_k2 = eta + 0.5 * dt * k1_eta
        nu_k2 = nu + 0.5 * dt * k1_nu
        k2_eta, k2_nu = self.forward_dynamics(eta_k2, nu_k2, tau)

        # k3
        eta_k3 = eta + 0.5 * dt * k2_eta
        nu_k3 = nu + 0.5 * dt * k2_nu
        k3_eta, k3_nu = self.forward_dynamics(eta_k3, nu_k3, tau)

        # k4
        eta_k4 = eta + dt * k3_eta
        nu_k4 = nu + dt * k3_nu
        k4_eta, k4_nu = self.forward_dynamics(eta_k4, nu_k4, tau)

        eta_next = eta + (dt / 6.0) * (k1_eta + 2.0 * k2_eta + 2.0 * k3_eta + k4_eta)
        nu_next = nu + (dt / 6.0) * (k1_nu + 2.0 * k2_nu + 2.0 * k3_nu + k4_nu)
        return eta_next, nu_next


# =============================================================================
# Coordinate Frame Utilities (Gazebo ENU/FLU <-> Fossen NED/FRD)
# =============================================================================
def gazebo_to_fossen_twist(lin_flu, ang_flu):
    """
    Transforms body velocities from Gazebo FLU (Forward-Left-Up)
    to Fossen FRD (Forward-Right-Down).
    """
    u = float(lin_flu[0])
    v = -float(lin_flu[1])
    w = -float(lin_flu[2])
    p = float(ang_flu[0])
    q = -float(ang_flu[1])
    r = -float(ang_flu[2])
    return np.array([u, v, w, p, q, r], dtype=float)


def fossen_to_gazebo_twist(nu_frd):
    """Transforms body velocities from Fossen FRD to Gazebo FLU."""
    return np.array([
        nu_frd[0],
        -nu_frd[1],
        -nu_frd[2],
        nu_frd[3],
        -nu_frd[4],
        -nu_frd[5]
    ], dtype=float)


def gazebo_to_fossen_pose(pos_enu, quat_enu):
    """
    Transforms position and quaternion from Gazebo World ENU (East-North-Up)
    to Fossen Inertial NED (North-East-Down) and Euler FRD.
    """
    x_enu, y_enu, z_enu = pos_enu
    # ENU -> NED:
    # N = y_enu, E = x_enu, D = -z_enu
    x_ned = y_enu
    y_ned = x_enu
    z_ned = -z_enu

    # Quaternion (qx, qy, qz, qw) to Euler in FLU
    qx, qy, qz, qw = quat_enu
    # Roll (x-axis rotation)
    sinr_cosp = 2.0 * (qw * qx + qy * qz)
    cosr_cosp = 1.0 - 2.0 * (qx * qx + qy * qy)
    roll_flu = math.atan2(sinr_cosp, cosr_cosp)

    # Pitch (y-axis rotation)
    sinp = 2.0 * (qw * qy - qz * qx)
    pitch_flu = math.copysign(math.pi / 2.0, sinp) if abs(sinp) >= 1.0 else math.asin(sinp)

    # Yaw (z-axis rotation)
    siny_cosp = 2.0 * (qw * qz + qx * qy)
    cosy_cosp = 1.0 - 2.0 * (qy * qy + qz * qz)
    yaw_flu = math.atan2(siny_cosp, cosy_cosp)

    # Convert Euler to FRD / NED
    # In FRD: roll = roll_flu, pitch = -pitch_flu, yaw = 90 deg - yaw_flu (or compass)
    phi_frd = roll_flu
    theta_frd = -pitch_flu
    psi_frd = -yaw_flu + math.pi * 0.5  # standard ENU heading to NED yaw

    eta_ned = np.array([x_ned, y_ned, z_ned, phi_frd, theta_frd, psi_frd], dtype=float)
    return eta_ned


if __name__ == '__main__':
    model = Fossen6DOFModel()
    print("Fossen 6-DOF Reference Model initialized successfully.")
    print("M Matrix:\n", model.M)
    print("W:", model.W, "N, B:", model.B, "N, Net Buoyancy:", model.B - model.W, "N")

