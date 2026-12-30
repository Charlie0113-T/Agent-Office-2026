"""shared_core package — minimal exports for integration.

Read-only bridge layer:
- RobotDataAccess class for structured access to upstream-analysis data
- Pydantic models for stable I/O contracts
"""

from .adapters import RobotDataAccess, RobotDataAccessError
from .models import (
    MarketSnapshot,
    DecisionPayload,
    IndicatorContext,
    ArchiveCaseMatch,
    SignalHistoryItem,
    SourceEntry,
)

__all__ = [
    "RobotDataAccess",
    "RobotDataAccessError",
    "MarketSnapshot",
    "DecisionPayload",
    "IndicatorContext",
    "ArchiveCaseMatch",
    "SignalHistoryItem",
    "SourceEntry",
]
