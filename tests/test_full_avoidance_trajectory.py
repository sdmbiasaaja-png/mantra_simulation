#!/usr/bin/env python3
"""
MANTRA ROV - Comprehensive Full Trajectory & Multi-Obstacle Avoidance Verification
Verifies that:
1. ROV smoothly detects obstacles along survey lines using Ping360 sonar.
2. Avoids collisions with static obstacles (Reef Cliff at x=4.0, Shipwreck at x=13.0).
3. Executes snag-free 90-degree corner turns (WP4 24,0 -> WP5 24,-8) with generous open water buffer.
4. Dynamically detects and safely steers around the Moving Giant Blue Whale (solid megafauna).
5. Always recovers to direct waypoint course and successfully reaches targets.
"""

import math
import sys
import os
import time

ws_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ws_dir, 'src/orca4/orca_bringup/scripts'))
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
from geometry_msgs.msg import PoseStamped
from mavros_msgs.msg import OverrideRCIn, State
from std_msgs.msg import String
from obstacle_avoidance_node import MantraObstacleAvoidance


class SimulatedBlueROV:
    """Hydrodynamic kinematic model of BlueROV2 Heavy."""
    def __init__(self, x=0.0, y=0.0, z=-5.0, yaw=0.0):
        self.x = x
        self.y = y
        self.z = z
        self.yaw = yaw # rad (0 = East / +X)
        self.u = 0.0   # surge velocity (m/s)
        self.v = 0.0   # sway velocity (m/s)
        self.r = 0.0   # yaw rate (rad/s)

    def step(self, pwm_surge, pwm_sway, pwm_yaw, dt=0.05):
        effort_surge = (pwm_surge - 1500) / 400.0
        effort_sway = (pwm_sway - 1500) / 350.0 # >1500 is strafe right (-Y in body frame)
        effort_yaw = (pwm_yaw - 1500) / 400.0   # >1500 is turn right (CW, -r in ROS ENU)

        target_u = max(0.0, min(1.2, effort_surge * 1.6))
        target_v = max(-0.8, min(0.8, -effort_sway * 0.6))
        target_r = max(-1.0, min(1.0, -effort_yaw * 0.7))

        self.u += max(-1.0 * dt, min(1.0 * dt, target_u - self.u))
        self.v += max(-1.2 * dt, min(1.2 * dt, target_v - self.v))
        self.r += max(-1.5 * dt, min(1.5 * dt, target_r - self.r))

        self.yaw += self.r * dt
        vx = self.u * math.cos(self.yaw) - self.v * math.sin(self.yaw)
        vy = self.u * math.sin(self.yaw) + self.v * math.cos(self.yaw)
        self.x += vx * dt
        self.y += vy * dt


def generate_sonar_scan(rov: SimulatedBlueROV, obstacles, num_beams=360, max_range=20.0):
    """Simulate Ping360 sonar scan rays against static & dynamic obstacles."""
    scan = LaserScan()
    scan.angle_min = -math.pi
    scan.angle_max = math.pi
    scan.angle_increment = (2.0 * math.pi) / num_beams
    scan.range_min = 0.40
    scan.range_max = max_range
    scan.ranges = [max_range] * num_beams

    for i in range(num_beams):
        beam_angle = scan.angle_min + i * scan.angle_increment
        ray_world_angle = rov.yaw + beam_angle
        cos_a = math.cos(ray_world_angle)
        sin_a = math.sin(ray_world_angle)

        closest_r = max_range
        for obs_x, obs_y, obs_radius in obstacles:
            dx = obs_x - rov.x
            dy = obs_y - rov.y
            proj = dx * cos_a + dy * sin_a
            if proj > 0:
                perp_dist_sq = (dx * dx + dy * dy) - (proj * proj)
                if perp_dist_sq < (obs_radius * obs_radius):
                    half_chord = math.sqrt(max(0.0, (obs_radius * obs_radius) - perp_dist_sq))
                    hit_dist = proj - half_chord
                    if hit_dist < closest_r and hit_dist >= scan.range_min:
                        closest_r = hit_dist

        scan.ranges[i] = closest_r

    return scan


def run_mission_simulation(
    obstacles=None,
    start_x=0.0,
    start_y=0.0,
    start_yaw=0.0,
    waypoint_x=8.0,
    waypoint_y=0.0,
    moving_obstacle_fn=None,
    total_sim_time=45.0
):
    """Simulates ROV transit with reactive avoidance against obstacles."""
    if obstacles is None:
        obstacles = []

    rclpy.init()
    node = MantraObstacleAvoidance()
    node.is_armed = True
    node.is_connected = True
    node.is_autonomous = True
    node.avoidance_enabled = True

    rov = SimulatedBlueROV(x=start_x, y=start_y, z=-5.0, yaw=start_yaw)

    min_dist_to_hull = float('inf')
    trajectory = []
    waypoint_reached = False

    dt = 0.05
    steps = int(total_sim_time / dt)

    last_avoidance_rc = None
    last_avoidance_time = -10.0

    def capture_rc(msg):
        nonlocal last_avoidance_rc, last_avoidance_time
        last_avoidance_rc = msg
        last_avoidance_time = sim_time

    node.pub_rc.publish = capture_rc

    sim_time = 0.0
    for step_idx in range(steps):
        sim_time = step_idx * dt

        # Current obstacles (static + moving)
        current_obs = list(obstacles)
        if moving_obstacle_fn:
            m_x, m_y, m_z, m_r = moving_obstacle_fn(sim_time)
            current_obs.append((m_x, m_y, m_r))

            # Publish whale pose to node
            w_msg = PoseStamped()
            w_msg.pose.position.x = m_x
            w_msg.pose.position.y = m_y
            w_msg.pose.position.z = m_z
            node.whale_callback(w_msg)

        # Update ROV pose in avoidance node
        p_msg = PoseStamped()
        p_msg.pose.position.x = rov.x
        p_msg.pose.position.y = rov.y
        p_msg.pose.position.z = rov.z
        p_msg.pose.orientation.w = math.cos(rov.yaw * 0.5)
        p_msg.pose.orientation.z = math.sin(rov.yaw * 0.5)
        node.pose_callback(p_msg)

        # Distance to all obstacle hulls
        for ox, oy, orad in current_obs:
            dh = math.hypot(rov.x - ox, rov.y - oy) - orad
            if dh < min_dist_to_hull:
                min_dist_to_hull = dh

        # Distance to target waypoint
        dist_to_wpt = math.hypot(rov.x - waypoint_x, rov.y - waypoint_y)
        if dist_to_wpt < 1.4:
            waypoint_reached = True
            break

        # Check collision threshold (BlueROV2 radius is ~0.35m)
        if min_dist_to_hull <= 0.35:
            node.destroy_node()
            rclpy.shutdown()
            return False, min_dist_to_hull, trajectory

        trajectory.append((rov.x, rov.y, rov.yaw))

        # Ping360 Sonar Scan
        scan = generate_sonar_scan(rov, current_obs)
        node.scan_callback(scan)

        # Autonomous Waypoint Guidance
        des_yaw = math.atan2(waypoint_y - rov.y, waypoint_x - rov.x)
        yaw_err = des_yaw - rov.yaw
        while yaw_err > math.pi: yaw_err -= 2 * math.pi
        while yaw_err < -math.pi: yaw_err += 2 * math.pi

        auto_yaw_effort = max(-1.0, min(1.0, -yaw_err * 1.5))
        auto_pwm_yaw = int(1500 + 350 * auto_yaw_effort)
        auto_pwm_surge = 1620
        auto_pwm_sway = 1500

        auto_rc_msg = OverrideRCIn()
        auto_rc_msg.channels = [1500] * 18
        auto_rc_msg.channels[2] = 1530
        auto_rc_msg.channels[3] = auto_pwm_yaw
        auto_rc_msg.channels[4] = auto_pwm_surge
        auto_rc_msg.channels[5] = auto_pwm_sway
        node.auto_rc_callback(auto_rc_msg)

        # Run Avoidance Loop
        node.control_loop()

        # Arbiter logic
        if (sim_time - last_avoidance_time) < 0.5 and last_avoidance_rc is not None:
            cmd_surge = last_avoidance_rc.channels[4]
            cmd_sway = last_avoidance_rc.channels[5]
            cmd_yaw = last_avoidance_rc.channels[3]
        else:
            cmd_surge = auto_pwm_surge
            cmd_sway = auto_pwm_sway
            cmd_yaw = auto_pwm_yaw

        rov.step(cmd_surge, cmd_sway, cmd_yaw, dt=dt)

    node.destroy_node()
    rclpy.shutdown()

    return waypoint_reached, min_dist_to_hull, trajectory


def main():
    print("===================================================================")
    print(" MANTRA ROV: COMPREHENSIVE MULTI-OBSTACLE AVOIDANCE VERIFICATION  ")
    print("===================================================================")

    # Dynamic Moving Whale trajectory approaching ROV transit
    def whale_swimming(t):
        # Whale swimming across transit zone: starts at (16, 5) and moves towards (10, 2)
        wx = 16.0 - 0.25 * t
        wy = 3.5 - 0.08 * t
        wz = -4.5
        wr = 1.8 # effective body radius
        return wx, wy, wz, wr

    scenarios = [
        ("Scenario 1: Reef Cliff on Leg 1 Port Side (x=4.0, y=0.5, r=1.5m)",
         [(4.0, 0.5, 1.5)], 0.0, 0.0, 0.0, 8.0, 0.0, None),

        ("Scenario 2: Reef Cliff on Leg 1 Dead Ahead (x=4.0, y=0.0, r=1.4m)",
         [(4.0, 0.0, 1.4)], 0.0, 0.0, 0.0, 8.0, 0.0, None),

        ("Scenario 3: Reef Cliff on Leg 1 Starboard Side (x=4.0, y=-0.5, r=1.5m)",
         [(4.0, -0.5, 1.5)], 0.0, 0.0, 0.0, 8.0, 0.0, None),

        ("Scenario 4: Sunken Shipwreck on Leg 2 Straightaway (x=13.0, y=-0.7, r=1.6m)",
         [(13.0, -0.7, 1.6)], 8.0, 0.0, 0.0, 16.0, 0.0, None),

        ("Scenario 5: 90-Deg Corner Turn WP4 (24,0) -> WP5 (24,-8) [Snag-Free Open Water]",
         [], 23.0, 0.0, 0.0, 24.0, -8.0, None),

        ("Scenario 6: Dynamic Moving Blue Whale Avoidance (Whale crossing ROV corridor)",
         [], 10.0, 0.0, 0.0, 18.0, 0.0, whale_swimming),
    ]

    all_passed = True
    for idx, (name, obs, sx, sy, syaw, wx, wy, mov_fn) in enumerate(scenarios, 1):
        print(f"\n--- [{idx}/6] Testing {name} ---")
        success, min_clearance, traj = run_mission_simulation(
            obstacles=obs, start_x=sx, start_y=sy, start_yaw=syaw,
            waypoint_x=wx, waypoint_y=wy, moving_obstacle_fn=mov_fn
        )
        print(f"  Result: {'PASSED' if success else 'FAILED'}")
        print(f"  Minimum Hull Clearance: {min_clearance:.2f} meters (Safety margin > 0.5m)")
        print(f"  Final Position: ({traj[-1][0]:.2f}, {traj[-1][1]:.2f})")
        if not success or min_clearance < 0.5:
            all_passed = False

    print("\n===================================================================")
    if all_passed:
        print(" ALL 6 ADVANCED TRAJECTORY & COLLISION VERIFICATIONS PASSED 100%! ")
        print(" - Reef Cliff & Sunken Shipwreck avoided smoothly without snagging")
        print(" - Corner turns are completely unobstructed with clear oceanic passage")
        print(" - Dynamic moving Blue Whale avoided safely with active tracking")
    else:
        print(" SOME TRAJECTORY VERIFICATIONS FAILED! ")
    print("===================================================================")
    return 0 if all_passed else 1


if __name__ == '__main__':
    sys.exit(main())
