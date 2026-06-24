"""
Stage 3 contract: Schema Generation.

Four independent sub-schemas are generated (UI, API, DB, Auth), each
validated on its own, then stitched into FullAppSchema for Stage 4
(refine.py) to cross-check. Keeping them as separate Pydantic models
(rather than one giant blob) is what lets refine.py regenerate ONE
layer without throwing away the other three — "repair, don't retry".
"""

from __future__ import annotations
from typing import List, Optional, Literal
from pydantic import BaseModel, Field

HttpMethod = Literal["GET", "POST", "PUT", "PATCH", "DELETE"]


# ---------- UI ----------

class UIComponent(BaseModel):
    type: str = Field(..., description="e.g. Table, Form, Card, Chart, Button")
    label: Optional[str] = None
    bind_api: Optional[str] = Field(None, description="id of the APIEndpoint this component reads/writes")
    props: dict = Field(default_factory=dict)


class UIPage(BaseModel):
    name: str
    route: str
    components: List[UIComponent] = Field(default_factory=list)
    roles_allowed: List[str] = Field(default_factory=list)


class UISchema(BaseModel):
    pages: List[UIPage] = Field(default_factory=list)


# ---------- API ----------

class APIParam(BaseModel):
    name: str
    type: str
    required: bool = True


class APIEndpoint(BaseModel):
    id: str = Field(..., description="stable unique id, e.g. 'contacts.list'")
    path: str
    method: HttpMethod
    entity: str = Field(..., description="which DB entity this endpoint operates on")
    params: List[APIParam] = Field(default_factory=list)
    body_fields: List[APIParam] = Field(default_factory=list)
    roles_allowed: List[str] = Field(default_factory=list)
    requires_premium: bool = False


class APISchema(BaseModel):
    endpoints: List[APIEndpoint] = Field(default_factory=list)


# ---------- DB ----------

class DBColumn(BaseModel):
    name: str
    type: str = Field(..., description="sql-ish type: varchar|int|float|boolean|date|datetime|uuid|fk")
    primary_key: bool = False
    foreign_key: Optional[str] = Field(None, description="'<Table>.<column>' if this is a FK")
    nullable: bool = True


class DBTable(BaseModel):
    name: str
    columns: List[DBColumn] = Field(default_factory=list)


class DBSchema(BaseModel):
    tables: List[DBTable] = Field(default_factory=list)


# ---------- Auth ----------

class Permission(BaseModel):
    role: str
    actions: List[str] = Field(default_factory=list, description="e.g. ['contacts:read', 'contacts:write']")


class AuthSchema(BaseModel):
    roles: List[str] = Field(default_factory=list)
    permissions: List[Permission] = Field(default_factory=list)
    auth_type: Literal["jwt", "session"] = "jwt"


# ---------- Combined ----------

class FullAppSchema(BaseModel):
    """What Stage 3 hands to Stage 4. Everything refine.py checks lives across these four."""
    ui: UISchema
    api: APISchema
    db: DBSchema
    auth: AuthSchema


class ValidationIssue(BaseModel):
    layer: Literal["ui", "api", "db", "auth", "cross-layer"]
    severity: Literal["error", "warning"]
    code: str
    message: str
    location: Optional[str] = None
    auto_repairable: bool = False


class PipelineResult(BaseModel):
    """Final return type of the whole compiler — what the live demo / API serves."""
    success: bool
    app_name: str
    schema_: FullAppSchema = Field(..., alias="schema")
    issues: List[ValidationIssue] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    clarifications_needed: List[str] = Field(default_factory=list)
    retries_per_stage: dict = Field(default_factory=dict)
    latency_ms: dict = Field(default_factory=dict)

    class Config:
        populate_by_name = True