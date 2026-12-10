#ifndef PMANTRACONTROLLER_HEADER
#define PMANTRACONTROLLER_HEADER

#include "MOOS/libMOOS/MOOSLib.h"
#include <string>
#include <vector>
#include <cmath>

class pMantraController : public CMOOSApp
{
public:
  pMantraController();
  virtual ~pMantraController() {}

protected:
  bool OnNewMail(MOOSMSG_LIST &NewMail);
  bool Iterate();
  bool OnConnectToServer();
  bool OnStartUp();
  void RegisterVariables();

  // 6 Pillars Core Implementations
  double computeScheduledGain(double speed, const std::string &param_name);
  double computeL1AdaptiveDisturbance(double r_cmd, double r_actual, double dt);
  double computeOuterHeadingLoop(double hdg_err, double speed);
  double computeInnerRateLoop(double r_cmd, double r_actual, double dt);
  double computeCornerBraking(double dist_to_wp, double turn_angle_deg);
  double computeGentleArcRejoin(double cte, double base_speed);

private:
  // State variables from MOOSDB
  double m_nav_x;
  double m_nav_y;
  double m_nav_heading;
  double m_nav_speed;
  double m_nav_yaw_rate;
  double m_nav_depth;

  // Setpoints from IvP Helm
  double m_des_heading;
  double m_des_speed;
  double m_des_depth;

  // Pillar 1: Cascaded loops & counter-rudder state
  double m_last_rate_err;
  double m_rate_err_integral;
  double m_last_time;
  bool   m_counter_rudder_active;

  // Pillar 2: L1 Adaptive Control state
  double m_l1_state_pred_r;
  double m_l1_sigma_hat;
  double m_l1_filtered_u;
  double m_l1_bandwidth;   // a_m
  double m_l1_gamma;       // Adaptation gain
  double m_l1_cutoff_hz;   // Filter cutoff

  // Pillar 3: Gain scheduling configuration
  double m_kp_heading_base;
  double m_kp_rate_base;
  double m_kd_rate_base;
  double m_ki_rate_base;

  // Pillar 4 & 5: Waypoint arc lead point & corner braking
  double m_lead_distance;
  double m_corner_brake_dist;
  double m_arc_speed;
  double m_cruise_speed;
  double m_dist_to_next_wp;
  double m_turn_angle_deg;

  // Pillar 6: Off-track recovery
  double m_cross_track_err;
  double m_max_rejoin_angle_deg;

  // Outputs
  double m_actuator_yaw_effort;
  double m_actuator_thrust;
};

#endif

