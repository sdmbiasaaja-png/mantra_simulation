#include <iostream>
#include <cstdlib>
#include "pMantraController_Info.h"

using namespace std;

void showSynopsis()
{
  cout << "============================================================================" << endl;
  cout << "pMantraController: Scheduled, Adaptive, Cascaded MOOS Controller for MANTRA  " << endl;
  cout << "============================================================================" << endl;
}

void showHelpAndExit()
{
  showSynopsis();
  cout << "Usage: pMantraController file.moos [OPTIONS]                              " << endl;
  cout << "                                                                          " << endl;
  cout << "Options:                                                                  " << endl;
  cout << "  --example, -e : Display example MOOS configuration block.               " << endl;
  cout << "  --help, -h    : Display this help message.                              " << endl;
  exit(0);
}

void showExampleConfigAndExit()
{
  cout << "ProcessConfig = pMantraController                                         " << endl;
  cout << "{                                                                         " << endl;
  cout << "  AppTick    = 20                                                         " << endl;
  cout << "  CommsTick  = 20                                                         " << endl;
  cout << "                                                                          " << endl;
  cout << "  // Outer Loop: Heading Error -> Desired Turn Rate                       " << endl;
  cout << "  kp_heading           = 1.10                                             " << endl;
  cout << "                                                                          " << endl;
  cout << "  // Inner Loop: Turn Rate Error -> Yaw Torque / Actuator                 " << endl;
  cout << "  kp_rate              = 0.85                                             " << endl;
  cout << "  kd_rate              = 0.35                                             " << endl;
  cout << "  ki_rate              = 0.05                                             " << endl;
  cout << "                                                                          " << endl;
  cout << "  // L1 Adaptive Disturbance Estimator                                    " << endl;
  cout << "  adaptive_bandwidth   = 1.50   // a_m                                    " << endl;
  cout << "  adaptive_gamma       = 4.00   // Adaptation gain                        " << endl;
  cout << "  adaptive_cutoff_hz   = 0.80   // Low-pass filter cutoff                 " << endl;
  cout << "                                                                          " << endl;
  cout << "  // Speed Gain Scheduling                                                " << endl;
  cout << "  speed_table_low      = 0.30:kp=1.35,kd=0.25                             " << endl;
  cout << "  speed_table_cruise   = 0.65:kp=1.00,kd=0.35                             " << endl;
  cout << "  speed_table_high     = 1.00:kp=0.75,kd=0.55                             " << endl;
  cout << "                                                                          " << endl;
  cout << "  // Waypoint Arc Lead Point & Corner Braking                             " << endl;
  cout << "  lead_distance        = 2.50                                             " << endl;
  cout << "  corner_brake_dist    = 3.50                                             " << endl;
  cout << "  arc_speed            = 0.38                                             " << endl;
  cout << "  cruise_speed         = 0.80                                             " << endl;
  cout << "}                                                                         " << endl;
  exit(0);
}

void showInterfaceAndExit()
{
  showSynopsis();
  cout << "Subscriptions: NAV_X, NAV_Y, NAV_HEADING, NAV_SPEED, NAV_YAW_RATE,      " << endl;
  cout << "               DESIRED_HEADING, DESIRED_SPEED, DESIRED_DEPTH             " << endl;
  cout << "Publications:  DESIRED_RUDDER, DESIRED_THRUST, MANTRA_CMD_VEL_YAW,       " << endl;
  cout << "               MANTRA_ADAPTIVE_DISTURBANCE, MANTRA_CONTROL_STAGE         " << endl;
  exit(0);
}

void showReleaseInfoAndExit()
{
  showSynopsis();
  cout << "Release 2.0 (MANTRA Scheduled, Adaptive, Cascaded Suite)                  " << endl;
  exit(0);
}

