#!/usr/bin/env python3
"""
MANTRA ROV — Subsea Control System & Telemetry Console (Industrial HMI)
-----------------------------------------------------------------------
Primary launcher for the MANTRA ROV Industrial Control System GUI:
- Supports live switching across Cascaded PID, 18-State LQR-I, and Proposed FF + LQR-I
- 8-Thruster T200 Vectored Propulsion Interlocks & 3D Station Keeping
- Multi-Mode Tactical Suite (pMarineViewer Satellite Map, RViz Sonar, 3D Digital Twin)
- Real-Time Oscilloscopes, Step/Disturbance Suite & MATLAB/CSV/300-DPI Export
"""

from pid_tuner import DashboardControlGui, RovControlSystemGui, main

__all__ = ["DashboardControlGui", "RovControlSystemGui", "main"]

if __name__ == "__main__":
    main()
