"""Pydantic v2 schemas for greenhouse alert records."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

AlertSeverity = Literal["INFO", "WARNING", "CRITICAL"]
AlertStatus = Literal["ACTIVE", "RESOLVED"]


class AlertItem(BaseModel):
    """Structured alert entry tracked by the digital twin."""

    model_config = ConfigDict(extra="forbid")

    alert_id: str = Field(..., min_length=1)
    type: str = Field(..., min_length=1)
    severity: AlertSeverity
    sensor: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    created_at: datetime
    resolved_at: Optional[datetime] = None
    status: AlertStatus
