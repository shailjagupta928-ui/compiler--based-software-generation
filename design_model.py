"""
Stage 2 contract: System Design Layer.

Converts IntentModel -> architecture: entities w/ fields & relations,
pages, roles, flows, business rules. This is the layer that Stage 3
(schema generation) fans out from — UI/API/DB schemas are each derived
from THIS object, which is why cross-layer consistency is checkable:
they all trace back to the same EntityDesign list.
"""

from __future__ import annotations
from typing import List
from pydantic import BaseModel, Field, model_validator

from .intent_model import Role


class EntityField(BaseModel):
    name: str
    type: str = Field(..., description="logical type: string|int|float|bool|date|datetime|enum|relation")
    required: bool = True
    enum_values: List[str] = Field(default_factory=list)


class EntityDesign(BaseModel):
    name: str
    fields: List[EntityField] = Field(default_factory=list)
    relations: List[str] = Field(default_factory=list, description="names of other entities this relates to")

    @model_validator(mode="after")
    def must_have_id_concept(self):
        # every entity gets an implicit primary key downstream; nothing to enforce here yet,
        # left as an extension point for stricter domain rules.
        return self


class PageDesign(BaseModel):
    name: str
    route: str
    components: List[str] = Field(default_factory=list, description="logical component names, e.g. 'Table:Contact'")
    roles_allowed: List[str] = Field(default_factory=list)


class FlowStep(BaseModel):
    step: str
    actor_role: str


class AppDesign(BaseModel):
    app_name: str
    entities: List[EntityDesign] = Field(default_factory=list)
    pages: List[PageDesign] = Field(default_factory=list)
    roles: List[Role] = Field(default_factory=list)
    flows: List[List[FlowStep]] = Field(default_factory=list)
    business_rules: List[str] = Field(
        default_factory=list,
        description="plain-language rules, e.g. 'Only admin role can view analytics page'",
    )

    def entity_names(self) -> List[str]:
        return [e.name for e in self.entities]

    def role_names(self) -> List[str]:
        return [r.name for r in self.roles]