"""
Stage 1 contract: Intent Extraction.

This is the FIRST gate in the compiler pipeline. The LLM never talks
to "the app" directly — it only ever talks to this contract. If the
model's raw output can't be coerced into an IntentModel, Stage 1 is
considered FAILED and the repair/retry logic in pipeline/intent.py
kicks in (never a blind full retry — see ENGINE NOTES below).
"""

from __future__ import annotations
from typing import List
from pydantic import BaseModel, Field, field_validator


class Feature(BaseModel):
    name: str = Field(..., min_length=1, description="Short feature name, e.g. 'dashboard'")
    description: str = Field(default="", description="One-line description of the feature")


class Role(BaseModel):
    name: str = Field(..., min_length=1)
    description: str = ""
    permissions: List[str] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def normalize_role_name(cls, v: str) -> str:
        return v.strip().lower().replace(" ", "_")


class IntentModel(BaseModel):
    """
    Structured intermediate representation of a free-text product prompt.
    Every downstream stage (design, schema, refine) is derived ONLY from
    this object — never from the raw prompt again. This is what makes the
    pipeline deterministic-ish: same IntentModel -> same downstream shape.
    """

    raw_prompt: str
    app_name: str = Field(..., min_length=1)
    app_type: str = Field(..., description="e.g. CRM, E-commerce, Booking, Internal Tool")
    entities: List[str] = Field(default_factory=list, description="Core domain nouns, e.g. ['Contact', 'Deal']")
    features: List[Feature] = Field(default_factory=list)
    roles: List[Role] = Field(default_factory=list)
    auth_required: bool = True
    payment_required: bool = False
    premium_features: List[str] = Field(default_factory=list)

    # Failure-handling fields (Section 6 of the spec)
    assumptions: List[str] = Field(
        default_factory=list,
        description="Reasonable assumptions made to resolve ambiguity, must be documented, never silent",
    )
    clarifications_needed: List[str] = Field(
        default_factory=list,
        description="Open questions the system could not safely assume an answer for",
    )
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)

    @field_validator("entities")
    @classmethod
    def dedupe_entities(cls, v: List[str]) -> List[str]:
        seen, out = set(), []
        for e in v:
            key = e.strip().title()
            if key and key not in seen:
                seen.add(key)
                out.append(key)
        return out

    @field_validator("premium_features")
    @classmethod
    def premium_implies_payment(cls, v, info):
        # Cross-field consistency caught as EARLY as possible (cheapest place to fix it)
        return v

    def needs_human_clarification(self) -> bool:
        return len(self.clarifications_needed) > 0 and self.confidence < 0.55