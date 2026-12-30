"""Minimal schemas module shim for smoke testing.

In production, these would be full Pydantic models with validation.
For smoke tests, we provide minimal dataclass-like definitions.
"""

from enum import Enum
from typing import Any, Optional, Dict
from datetime import datetime
from uuid import uuid4


class TaskStatus(str, Enum):
    """Task execution status."""
    initialized = "initialized"
    running = "running"
    waiting_review = "waiting_review"
    completed = "completed"
    failed = "failed"


class MarketSnapshot:
    """Market snapshot output."""
    btc_price: Optional[float] = None
    change_24h: Optional[float] = None
    as_of: Optional[str] = None


class StrategyDecision:
    """Strategy decision output."""
    action: Optional[str] = None
    regime: Optional[str] = None
    position_band: Optional[str] = None


class TaskRun:
    """Represents a task execution run."""

    def __init__(
        self,
        agent_id: str,
        model_name: str,
        prompt_version: str,
        input_data: Dict[str, Any],
        status: TaskStatus = TaskStatus.initialized,
    ):
        self.run_id = str(uuid4())
        self.agent_id = agent_id
        self.model_name = model_name
        self.prompt_version = prompt_version
        self.input_data = input_data
        self.status = status
        self.output_data: Optional[Dict[str, Any]] = None
        self.error_message: Optional[str] = None
        self.created_at = datetime.utcnow().isoformat()
