from datetime import datetime
from uuid import uuid4
from .entities import BoundEvidence
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, JsonValue

Status = Literal["SUCCESS", "FAILED", "PENDING", "NOT_FOUND", "RPC_ERROR", "REJECTED"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Result(Strict):
    tool: str
    execution_id: str = Field(default_factory=lambda: str(uuid4()))
    entity: BoundEvidence | None = None
    partial_observation: dict[str, JsonValue] | None = None
    execution_status: Literal["OK", "ERROR"]
    chain_id: int | None = None
    transaction_hash: str | None = None
    transaction_status: Status | None = None
    facts: dict[str, JsonValue] = Field(default_factory=dict)
    failure_reason: dict[str, JsonValue] | None = None
    evidence_source: Literal["LIVE_RPC", "HISTORICAL_DATASET", "TRANSACTION_DB"] | None = None
    verification_status: Literal["VERIFIED", "RECORDED", "UNKNOWN", "UNAVAILABLE"]
    error_code: str | None = None
    error_details: str | None = None
    observed_at: datetime
    duration_ms: float = Field(ge=0)




