from pydantic import BaseModel, Field
from typing import Literal

class Citation(BaseModel):
    source: str
    section: str | None
    quoted_text: str
    chunk_id: str

class RecommendedAction(BaseModel):
    action_type: Literal["create_case", "update_posture", "add_event", "add_deadline", "generate_draft", "trigger_handoff", "request_user_input", "no_action"]
    details: dict
    needs_confirmation: bool
    reasoning: str

class AnalyserOutput(BaseModel):
    observations: list[str]
    extracted_facts: dict = Field(default_factory=dict)
    recommended_actions: list[RecommendedAction]
    handoff_recommended: bool
    handoff_reason: str | None
    citations: list[Citation]
    confidence: Literal["low", "medium", "high"]
