#!/usr/bin/env python3
"""
MANTRA ROV — Industrial Offshore Subsea Control Console (Canonical Entry Point)
-------------------------------------------------------------------------------
Supports:
  --mode sim   (Default) Gazebo Harmonic SIL + ArduSub SITL + MOOS-IvP Demo Mode
  --mode real  Offshore / Pool / HIL Pixhawk 6C Hardware Mode (100% Gazebo tools stripped)
  --theme dark (Default) ISA-101 Matte Dark Bridge Mode
  --theme light High-Contrast Sunlight Deck Mode
  --camera-topic Custom ROS 2 sensor_msgs/Image topic
"""

import argparse
import sys
from typing import List, Optional

from PyQt5.QtWidgets import QApplication, QStyleFactory

from hmi.main_window import (
    DashboardControlGui,
    OffshoreControlWindow,
    PidTunerGui,
    RovControlSystemGui,
    safe_float,
)
from hmi.ros_link import Ros2Listener

__all__ = [
    "OffshoreControlWindow",
    "DashboardControlGui",
    "RovControlSystemGui",
    "PidTunerGui",
    "Ros2Listener",
    "safe_float",
    "parse_cli_args",
    "main",
]


def parse_cli_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="dashboard_control.py",
        description="MANTRA ROV Industrial Offshore Control & Telemetry Console (ISA-101)",
    )
    parser.add_argument(
        "--mode",
        choices=("sim", "real"),
        default="sim",
        help="Operating mode: 'sim' (default, Gazebo SIL) or 'real' (Pixhawk 6C / Pool / Sea, strips all sim tools)",
    )
    parser.add_argument(
        "--theme",
        choices=("dark", "light"),
        default="dark",
        help="Color theme: 'dark' (Dark Bridge) or 'light' (High-Contrast Sunlight)",
    )
    parser.add_argument(
        "--camera-topic",
        default="",
        help="ROS 2 Image topic for Pilot View optical feed (defaults: /stereo_left in sim, /camera/image_raw in real)",
    )
    args, _unknown = parser.parse_known_args(argv)
    return args


def main(argv: Optional[List[str]] = None) -> int:
    cli_args = parse_cli_args(sys.argv[1:] if argv is None else argv)
    app = QApplication.instance()
    owns_app = app is None
    if owns_app:
        app = QApplication(sys.argv)
    app.setStyle(QStyleFactory.create("Fusion"))

    gui = OffshoreControlWindow(
        op_mode=cli_args.mode,
        initial_theme=cli_args.theme,
        camera_topic=cli_args.camera_topic,
    )
    gui.show()
    if owns_app:
        sys.exit(app.exec_())
    return 0


if __name__ == "__main__":
    main()
