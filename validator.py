"""
Pure-logic validator for FullAppSchema.

Deliberately has ZERO LLM calls — every check here is deterministic Python so
that "same input -> same validation result" always holds, regardless of model
variance upstream. This is the layer that DETECTS problems; refine.py decides
what to do about them (auto-repair vs regenerate).
"""

from __future__ import annotations
from typing import List
from models.schema_model import FullAppSchema, ValidationIssue
from models.design_model import AppDesign


def _table_columns(db_table_name: str, schema: FullAppSchema) -> set[str]:
    for t in schema.db.tables:
        if t.name == db_table_name:
            return {c.name for c in t.columns}
    return set()


def validate_full_schema(schema: FullAppSchema, design: AppDesign) -> List[ValidationIssue]:
    issues: List[ValidationIssue] = []

    db_table_names = {t.name for t in schema.db.tables}
    design_entity_names = set(design.entity_names())
    design_role_names = set(design.role_names())
    auth_role_names = set(schema.auth.roles)
    api_endpoint_ids = {e.id for e in schema.api.endpoints}

    # --- DB <-> Design: every entity must have a table, no orphan tables ---
    for ename in design_entity_names:
        if ename not in db_table_names:
            issues.append(ValidationIssue(
                layer="db", severity="error", code="MISSING_TABLE",
                message=f"Entity '{ename}' has no corresponding DB table.",
                location=ename, auto_repairable=True,
            ))
    for tname in db_table_names - design_entity_names:
        issues.append(ValidationIssue(
            layer="db", severity="warning", code="HALLUCINATED_TABLE",
            message=f"DB table '{tname}' does not correspond to any designed entity.",
            location=tname, auto_repairable=False,
        ))

    # --- API <-> DB: endpoint.entity must be a real table; body_fields must exist as columns ---
    for ep in schema.api.endpoints:
        if ep.entity not in db_table_names:
            issues.append(ValidationIssue(
                layer="cross-layer", severity="error", code="API_ENTITY_NOT_IN_DB",
                message=f"Endpoint '{ep.id}' references entity '{ep.entity}' which has no DB table.",
                location=ep.id, auto_repairable=False,
            ))
            continue
        cols = _table_columns(ep.entity, schema)
        for f in ep.body_fields:
            if f.name not in cols and f.name not in ("id",):
                issues.append(ValidationIssue(
                    layer="cross-layer", severity="error", code="API_FIELD_NOT_IN_DB",
                    message=(
                        f"Endpoint '{ep.id}' body field '{f.name}' has no matching "
                        f"column on table '{ep.entity}'."
                    ),
                    location=f"{ep.id}.{f.name}", auto_repairable=True,
                ))

    # --- API roles must exist in Auth ---
    for ep in schema.api.endpoints:
        for role in ep.roles_allowed:
            if role not in auth_role_names:
                issues.append(ValidationIssue(
                    layer="cross-layer", severity="error", code="API_ROLE_UNKNOWN",
                    message=f"Endpoint '{ep.id}' allows role '{role}' which is not in AuthSchema.roles.",
                    location=ep.id, auto_repairable=True,
                ))

    # --- UI bind_api must reference a real endpoint id ---
    for page in schema.ui.pages:
        for comp in page.components:
            if comp.bind_api and comp.bind_api not in api_endpoint_ids:
                issues.append(ValidationIssue(
                    layer="cross-layer", severity="error", code="UI_BINDS_UNKNOWN_API",
                    message=(
                        f"Page '{page.name}' component '{comp.type}' binds to API id "
                        f"'{comp.bind_api}' which does not exist in APISchema."
                    ),
                    location=f"{page.name}.{comp.type}", auto_repairable=True,
                ))
        for role in page.roles_allowed:
            if role not in auth_role_names:
                issues.append(ValidationIssue(
                    layer="cross-layer", severity="error", code="UI_ROLE_UNKNOWN",
                    message=f"Page '{page.name}' allows role '{role}' which is not in AuthSchema.roles.",
                    location=page.name, auto_repairable=True,
                ))

    # --- Auth roles must match design roles (no silent extra/missing roles) ---
    if auth_role_names != design_role_names:
        missing = design_role_names - auth_role_names
        extra = auth_role_names - design_role_names
        if missing:
            issues.append(ValidationIssue(
                layer="auth", severity="error", code="AUTH_MISSING_ROLES",
                message=f"AuthSchema is missing roles defined in design: {sorted(missing)}",
                auto_repairable=True,
            ))
        if extra:
            issues.append(ValidationIssue(
                layer="auth", severity="warning", code="AUTH_EXTRA_ROLES",
                message=f"AuthSchema defines roles not present in design: {sorted(extra)}",
                auto_repairable=False,
            ))

    # --- Premium gating consistency: any requires_premium endpoint implies payment concept ---
    premium_endpoints = [e.id for e in schema.api.endpoints if e.requires_premium]
    if premium_endpoints and not any("premium" in r.lower() or "paid" in r.lower() for r in design.business_rules):
        issues.append(ValidationIssue(
            layer="cross-layer", severity="warning", code="PREMIUM_GATING_UNDOCUMENTED",
            message=(
                f"Endpoints {premium_endpoints} are marked requires_premium but no "
                "business_rule documents premium gating."
            ),
            auto_repairable=False,
        ))

    return issues


def has_blocking_errors(issues: List[ValidationIssue]) -> bool:
    return any(i.severity == "error" for i in issues)