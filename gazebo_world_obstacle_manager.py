#!/usr/bin/env python3
"""Canonical re-export of GazeboWorldObstacleManager from moos_bridge."""
import os
import sys

_CANONICAL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src', 'moos_bridge', 'moos_bridge')
if _CANONICAL_DIR not in sys.path:
    sys.path.insert(0, _CANONICAL_DIR)

from src.moos_bridge.moos_bridge.gazebo_world_obstacle_manager import (  # noqa: E402,F401
    Obstacle3D,
    ClearanceDecision,
    GazeboWorldObstacleManager,
    get_obstacle_manager,
)
