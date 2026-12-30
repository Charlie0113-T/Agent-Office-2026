"""Adapters package for shared_core.

This file makes `agent-office/shared_core/adapters` importable.
"""
from shared_core.adapters.robot_data_access import RobotDataAccess, RobotDataAccessError

__all__ = ["RobotDataAccess", "RobotDataAccessError", "robot_data_access"]
