"""
FireSight-AI: Pydantic Data Models
Defines schema for status, incident logs, Dead Man's Switch telemetry, and alert webhooks.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class IncidentRecord(BaseModel):
    id: str
    timestamp: str
    threat_type: str
    confidence: float
    person_count: int
    snapshot_url: Optional[str] = None
    dispatch_status: str  # "DISARMED" | "DISPATCHED" | "PENDING"
    dispatch_details: Optional[str] = None


class SystemStatusResponse(BaseModel):
    status: str = Field(..., description="'SAFE', 'ESCALATING', 'DISARMED', or 'DISPATCHED'")
    countdown_seconds: int = Field(60, description="Seconds remaining before automated Twilio 911 dispatch")
    active_threat: bool = Field(False)
    threat_type: Optional[str] = None
    confidence: float = Field(0.0)
    person_count: int = Field(0)
    latest_snapshot_url: Optional[str] = None
    last_alert_time: Optional[str] = None
    dispatch_status: str = Field("IDLE", description="'IDLE', 'DISARMED', or 'DISPATCHED'")
    dispatch_message: Optional[str] = None


class AlertWebhookResponse(BaseModel):
    success: bool
    status: str
    message: str
    countdown_seconds: int
    snapshot_url: Optional[str] = None


class OverrideResponse(BaseModel):
    success: bool
    status: str
    message: str
