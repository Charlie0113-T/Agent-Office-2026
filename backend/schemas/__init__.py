"""Structured data contracts shared between agents."""

from pydantic import BaseModel, Field
from typing import Optional, Any
from datetime import datetime, date
from uuid import UUID, uuid4
from enum import Enum


class TaskStatus(str, Enum):
    queued = "queued"
    running = "running"
    waiting_review = "waiting_review"
    approved = "approved"
    failed = "failed"
    archived = "archived"


class AgentStatusEnum(str, Enum):
    idle = "idle"
    running = "running"
    blocked = "blocked"
    review = "review"
    failed = "failed"


class ChannelType(str, Enum):
    telegram = "telegram"
    x = "x"
    website = "website"
    email = "email"
    youtube = "youtube"


class MarketSnapshot(BaseModel):
    snapshot_date: date
    phase: str
    bottom_resonance: float
    top_risk: float
    btc_price: float
    key_observations: list[str] = []
    raw_data: dict = {}


class StrategyDecision(BaseModel):
    snapshot_id: Optional[UUID] = None
    decision_type: str
    summary: str
    details: dict = {}
    confidence: float = Field(ge=0.0, le=1.0)


class ContentDraft(BaseModel):
    channel: ChannelType
    title: str
    body: str
    version: int = 1
    metadata: dict = {}
    source_agent: str = ""
    source_run_id: str = ""


class ApprovalRecord(BaseModel):
    draft_id: UUID
    action: str
    reviewer_id: Optional[UUID] = None
    comment: Optional[str] = None


class SignalRecord(BaseModel):
    signal_date: date
    signal_type: str
    phase_at_signal: str
    judgment: str
    btc_price_at_signal: float
    linked_drafts: list[UUID] = []
    linked_snapshots: list[UUID] = []


class ArchiveDocument(BaseModel):
    category: str
    title: str
    body: str
    tags: list[str] = []
    source_type: Optional[str] = None


class PromptVersion(BaseModel):
    agent_id: str
    prompt_key: str
    version: int
    content: str
    is_active: bool = True
    change_note: Optional[str] = None


class TaskRun(BaseModel):
    task_id: UUID = Field(default_factory=uuid4)
    run_id: str = Field(default_factory=lambda: uuid4().hex[:12])
    task_type: str = ""
    agent_id: str = ""
    prompt_version: Optional[str] = None
    model_name: str = ""
    status: TaskStatus = TaskStatus.queued
    input_data: dict = {}
    output_data: dict = {}
    error_message: Optional[str] = None
