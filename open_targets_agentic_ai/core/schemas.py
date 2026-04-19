# core/schemas.py

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

from pydantic import BaseModel


@dataclass
class UserQuery:
    text: str
    user_id: str = "default_user"
    session_id: str = "default_session"


@dataclass
class PlanStep:
    step_id: int
    description: str
    tool_name: Optional[str] = None
    status: str = "pending"


@dataclass
class Plan:
    objective: str
    steps: List[PlanStep] = field(default_factory=list)


@dataclass
class EvidenceItem:
    source: str
    title: str
    content: Any
    confidence: float
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentState:
    query: str
    plan: Optional[Plan] = None
    retrieved_data: List[EvidenceItem] = field(default_factory=list)
    integrated_context: Dict[str, Any] = field(default_factory=dict)
    reasoning_trace: List[str] = field(default_factory=list)
    final_answer: str = ""
    validation_report: Dict[str, Any] = field(default_factory=dict)


# =========================================================
# Pydantic models for entity resolution
# =========================================================


class ResolvedEntity(BaseModel):
    """A resolved biomedical entity."""

    surface_form: Optional[str] = None
    type: Optional[str] = None  # "disease", "target", "drug"
    id: Optional[str] = None
    resolution_method: str  # "mapIds", "search", "not_found"


class QueryResolution(BaseModel):
    """Result of resolving a user query into entities."""

    query: str
    resolved_entities: List[ResolvedEntity]
    message: str
