#include <iterator>
#include <iostream>
#include <algorithm>
#include "MBUtils.h"
#include "pMantraController.h"

using namespace std;

pMantraController::pMantraController()
{
  m_nav_x = 0.0;
  m_nav_y = 0.0;
  m_nav_heading = 0.0;
  m_nav_speed = 0.0;
  m_nav_yaw_rate = 0.0;
  m_nav_depth = 0.0;

  m_des_heading = 0.0;
  m_des_speed = 0.0;
  m_des_depth = 0.0;

  m_last_rate_err = 0.0;
  m_rate_err_integral = 0.0;
  m_last_time = 0.0;
  m_counter_rudder_active = false;

  m_l1_state_pred_r = 0.0;
  m_l1_sigma_hat = 0.0;
  m_l1_filtered_u = 0.0;
  m_l1_bandwidth = 1.50;
  m_l1_gamma = 4.00;
  m_l1_cutoff_hz = 0.80;

  m_kp_heading_base = 1.10;
  m_kp_rate_base = 0.85;
  m_kd_rate_base = 0.35;
  m_ki_rate_base = 0.05;

  m_lead_distance = 2.50;
  m_corner_brake_dist = 3.50;
  m_arc_speed = 0.38;
  m_cruise_speed = 0.80;
  m_dist_to_next_wp = 10.0;
  m_turn_angle_deg = 0.0;

  m_cross_track_err = 0.0;
  m_max_rejoin_angle_deg = 35.0;

  m_actuator_yaw_effort = 0.0;
  m_actuator_thrust = 0.0;
}

bool pMantraController::OnNewMail(MOOSMSG_LIST &NewMail)
{
  MOOSMSG_LIST::iterator p;
  for(p=NewMail.begin(); p!=NewMail.end(); p++) {
    CMOOSMsg &msg = *p;
    string key   = msg.GetKey();

    if(key == "NAV_X")
      m_nav_x = msg.GetDouble();
    else if(key == "NAV_Y")
      m_nav_y = msg.GetDouble();
    else if(key == "NAV_HEADING")
      m_nav_heading = msg.GetDouble();
    else if(key == "NAV_SPEED")
      m_nav_speed = msg.GetDouble();
    else if(key == "NAV_YAW_RATE")
      m_nav_yaw_rate = msg.GetDouble();
    else if(key == "NAV_DEPTH")
      m_nav_depth = msg.GetDouble();
    else if(key == "DESIRED_HEADING")
      m_des_heading = msg.GetDouble();
    else if(key == "DESIRED_SPEED")
      m_des_speed = msg.GetDouble();
    else if(key == "DESIRED_DEPTH")
      m_des_depth = msg.GetDouble();
    else if(key == "WPT_DIST_TO_NEXT")
      m_dist_to_next_wp = msg.GetDouble();
    else if(key == "WPT_TURN_ANGLE")
      m_turn_angle_deg = msg.GetDouble();
    else if(key == "WPT_CROSS_TRACK_ERR")
      m_cross_track_err = msg.GetDouble();
  }
  return true;
}

bool pMantraController::OnConnectToServer()
{
  RegisterVariables();
  return true;
}

void pMantraController::RegisterVariables()
{
  Register("NAV_X", 0);
  Register("NAV_Y", 0);
  Register("NAV_HEADING", 0);
  Register("NAV_SPEED", 0);
  Register("NAV_YAW_RATE", 0);
  Register("NAV_DEPTH", 0);
  Register("DESIRED_HEADING", 0);
  Register("DESIRED_SPEED", 0);
  Register("DESIRED_DEPTH", 0);
  Register("WPT_DIST_TO_NEXT", 0);
  Register("WPT_TURN_ANGLE", 0);
  Register("WPT_CROSS_TRACK_ERR", 0);
}

bool pMantraController::OnStartUp()
{
  STRING_LIST sParams;
  m_MissionReader.GetConfiguration(GetAppName(), sParams);

  STRING_LIST::iterator p;
  for(p=sParams.begin(); p!=sParams.end(); p++) {
    string orig  = *p;
    string line  = tolower(orig);
    string param = biteStringX(line, '=');
    string value = stripBlankEnds(line);

    if(param == "kp_heading")
      m_kp_heading_base = atof(value.c_str());
    else if(param == "kp_rate")
      m_kp_rate_base = atof(value.c_str());
    else if(param == "kd_rate")
      m_kd_rate_base = atof(value.c_str());
    else if(param == "ki_rate")
      m_ki_rate_base = atof(value.c_str());
    else if(param == "adaptive_bandwidth")
      m_l1_bandwidth = atof(value.c_str());
    else if(param == "adaptive_gamma")
      m_l1_gamma = atof(value.c_str());
    else if(param == "adaptive_cutoff_hz")
      m_l1_cutoff_hz = atof(value.c_str());
    else if(param == "corner_brake_dist")
      m_corner_brake_dist = atof(value.c_str());
    else if(param == "arc_speed")
      m_arc_speed = atof(value.c_str());
    else if(param == "cruise_speed")
      m_cruise_speed = atof(value.c_str());
  }

  RegisterVariables();
  return true;
}

double pMantraController::computeScheduledGain(double speed, const string &param_name)
{
  // Look-up scheduling based on surge speed profile
  double s = max(0.1, min(1.2, speed));
  if(param_name == "kp_outer") {
    // High at low speed (1.35), lower at high speed (0.75)
    return m_kp_heading_base * (1.35 - 0.60 * ((s - 0.1) / 1.1));
  } else if(param_name == "kd_inner") {
    // Low damping at low speed, high damping at high speed to prevent snaking
    return m_kd_rate_base * (0.70 + 0.80 * ((s - 0.1) / 1.1));
  }
  return 1.0;
}

double pMantraController::computeL1AdaptiveDisturbance(double r_cmd, double r_actual, double dt)
{
  // 1. State Predictor: r_hat_dot = -a_m * r_hat + a_m * r_cmd + sigma_hat
  double r_hat_dot = -m_l1_bandwidth * m_l1_state_pred_r + m_l1_bandwidth * r_cmd + m_l1_sigma_hat;
  m_l1_state_pred_r += r_hat_dot * dt;

  // 2. Prediction Error: r_tilde = r_hat - r_actual
  double r_tilde = m_l1_state_pred_r - r_actual;

  // 3. Adaptation Law with projection: sigma_hat_dot = Gamma * r_tilde
  double sigma_dot = m_l1_gamma * r_tilde;
  m_l1_sigma_hat += sigma_dot * dt;
  m_l1_sigma_hat = max(-2.5, min(2.5, m_l1_sigma_hat)); // Projection bounds

  // 4. Low-pass filter C(s) = omega_c / (s + omega_c)
  double omega_c = 2.0 * M_PI * m_l1_cutoff_hz;
  double alpha = omega_c * dt / (1.0 + omega_c * dt);
  m_l1_filtered_u = (1.0 - alpha) * m_l1_filtered_u + alpha * (-m_l1_sigma_hat);

  return m_l1_filtered_u;
}

double pMantraController::computeOuterHeadingLoop(double hdg_err, double speed)
{
  double kp_outer = computeScheduledGain(speed, "kp_outer");
  double hdg_err_rad = hdg_err * M_PI / 180.0;
  double r_cmd = kp_outer * hdg_err_rad;

  // Saturation
  return max(-1.2, min(1.2, r_cmd));
}

double pMantraController::computeInnerRateLoop(double r_cmd, double r_actual, double dt)
{
  double rate_err = r_cmd - r_actual;
  double kp_inner = m_kp_rate_base;
  double kd_inner = computeScheduledGain(m_nav_speed, "kd_inner");

  // Counter-rudder inertia braking: if turning rapidly towards target, inject braking pulse
  m_counter_rudder_active = (r_cmd * r_actual < 0.0 && abs(rate_err) > 0.4);
  if(m_counter_rudder_active) {
    kd_inner *= 1.45; // Increase counter-torque
  }

  // Integral with anti-windup
  m_rate_err_integral += rate_err * dt;
  m_rate_err_integral = max(-0.4, min(0.4, m_rate_err_integral));

  double d_rate_err = (rate_err - m_last_rate_err) / max(0.001, dt);
  m_last_rate_err = rate_err;

  double u_pid = kp_inner * rate_err + kd_inner * d_rate_err + m_ki_rate_base * m_rate_err_integral;
  return max(-1.0, min(1.0, u_pid));
}

double pMantraController::computeCornerBraking(double dist_to_wp, double turn_angle_deg)
{
  if(turn_angle_deg < 25.0 || dist_to_wp > m_corner_brake_dist)
    return m_cruise_speed;

  // Smooth cosine deceleration ramp to arc speed
  double frac = dist_to_wp / m_corner_brake_dist;
  double modulated = m_arc_speed + (m_cruise_speed - m_arc_speed) * sin(frac * M_PI * 0.5);
  return max(m_arc_speed, min(m_cruise_speed, modulated));
}

double pMantraController::computeGentleArcRejoin(double cte, double base_speed)
{
  double abs_cte = abs(cte);
  if(abs_cte < 0.8)
    return base_speed;

  // Reduce speed gracefully when pushed far off track
  double speed_factor = 1.0 / (1.0 + 0.35 * (abs_cte - 0.8));
  return max(0.30, base_speed * speed_factor);
}

bool pMantraController::Iterate()
{
  double now = MOOSTime();
  if(m_last_time <= 0.0) m_last_time = now - 0.05;
  double dt = max(0.01, min(0.2, now - m_last_time));
  m_last_time = now;

  // Calculate wrapped heading error [-180, 180]
  double hdg_err = m_des_heading - m_nav_heading;
  while(hdg_err > 180.0)  hdg_err -= 360.0;
  while(hdg_err < -180.0) hdg_err += 360.0;

  // 1. Dynamic Speed Modulation (Corner Braking & Off-Track Recovery)
  double target_speed = computeCornerBraking(m_dist_to_next_wp, m_turn_angle_deg);
  target_speed = computeGentleArcRejoin(m_cross_track_err, target_speed);

  // 2. Outer Kinematic Loop: Heading Error -> Desired Turn Rate
  double r_cmd = computeOuterHeadingLoop(hdg_err, m_nav_speed);

  // 3. L1 Adaptive Disturbance Estimation (Current & Tether Drag)
  double u_adaptive = computeL1AdaptiveDisturbance(r_cmd, m_nav_yaw_rate, dt);

  // 4. Inner Dynamic Loop: Turn Rate Error -> Yaw Torque Effort
  double u_inner = computeInnerRateLoop(r_cmd, m_nav_yaw_rate, dt);

  // Total Control Output
  m_actuator_yaw_effort = max(-1.0, min(1.0, u_inner + u_adaptive));
  m_actuator_thrust = target_speed;

  // Publish to MOOSDB
  Notify("DESIRED_RUDDER", -m_actuator_yaw_effort * 100.0); // % scale
  Notify("MANTRA_CMD_VEL_YAW", -m_actuator_yaw_effort);
  Notify("MANTRA_ADAPTIVE_DISTURBANCE", m_l1_sigma_hat);
  Notify("MANTRA_CORNER_SPEED", target_speed);
  Notify("MANTRA_COUNTER_RUDDER", m_counter_rudder_active ? "TRUE" : "FALSE");

  return true;
}
