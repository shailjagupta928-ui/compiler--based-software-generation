"""
Stage 4: Refinement Layer (CORE of the whole system per the spec).

Strategy, in order of preference (cheapest/most-deterministic first):
  1. Deterministic auto-repair - fix mechanically-fixable issues in plain
     Python with zero LLM calls (drop a hallucinated field, add a missing
     role, etc). Fast, free, 100% reproducible.
  2. Targeted regeneration - if an issue can't be auto-repaired, regenerate
     ONLY the offending layer (e.g. just the API schema) by calling the
     relevant SchemaGenerator method again, this time WITH the validator's
     error messages injected into the prompt as feedback.
  3. Give up after MAX_REFINE_ROUNDS and report remaining issues honestly
     rather than silently shipping a broken schema.

This is what the spec means by "repair automatically OR re-generate
specific parts (not full retry blindly)".
"""

from __future__ import annotations
from typing import List, Tuple
from copy import deepcopy

from models.design_model import AppDesign
from models.schema_model import FullAppSchema, ValidationIssue, DBTable, DBColumn
from pipeline.validator import validate_full_schema, has_blocking_errors
from pipeline.schema import (
    SchemaGenerator, DB_SYSTEM_PROMPT, API_SYSTEM_PROMPT, UI_SYSTEM_PROMPT, AUTH_SYSTEM_PROMPT,
)

MAX_REFINE_ROUNDS = 3

LOGICAL_TO_SQL = {
    "string": "varchar", "int": "int", "float": "float", "bool": "boolean",
    "date": "date", "datetime": "datetime", "enum": "varchar", "relation": "uuid",
}


class Refiner:
    def __init__(self, generator: SchemaGenerator | None = None):
        self.generator = generator or SchemaGenerator()

    # ---------- deterministic auto-repairs ----------

    def _auto_repair(self, schema: FullAppSchema, design: AppDesign, issues: List[ValidationIssue]) -> bool:
        """Mutates `schema` in place. Returns True if anything was changed."""
        changed = False

        for issue in issues:
            if not issue.auto_repairable:
                continue

            if issue.code == "MISSING_TABLE":
                entity = next((e for e in design.entities if e.name == issue.location), None)
                if entity:
                    cols = [DBColumn(name="id", type="uuid", primary_key=True, nullable=False)]
                    for f in entity.fields:
                        cols.append(DBColumn(
                            name=f.name.lower(),
                            type=LOGICAL_TO_SQL.get(f.type, "varchar"),
                            nullable=not f.required,
                        ))
                    schema.db.tables.append(DBTable(name=entity.name, columns=cols))
                    changed = True

            elif issue.code == "API_FIELD_NOT_IN_DB":
                ep_id, _, field_name = issue.location.rpartition(".")
                for ep in schema.api.endpoints:
                    if ep.id == ep_id:
                        before = len(ep.body_fields)
                        ep.body_fields = [f for f in ep.body_fields if f.name != field_name]
                        if len(ep.body_fields) != before:
                            changed = True

            elif issue.code == "API_ROLE_UNKNOWN":
                for ep in schema.api.endpoints:
                    if ep.id == issue.location:
                        before = len(ep.roles_allowed)
                        ep.roles_allowed = [r for r in ep.roles_allowed if r in schema.auth.roles]
                        if len(ep.roles_allowed) != before:
                            changed = True

            elif issue.code == "UI_ROLE_UNKNOWN":
                for page in schema.ui.pages:
                    if page.name == issue.location:
                        before = len(page.roles_allowed)
                        page.roles_allowed = [r for r in page.roles_allowed if r in schema.auth.roles]
                        if len(page.roles_allowed) != before:
                            changed = True

            elif issue.code == "UI_BINDS_UNKNOWN_API":
                page_name, _, comp_type = issue.location.partition(".")
                for page in schema.ui.pages:
                    if page.name == page_name:
                        for comp in page.components:
                            if comp.type == comp_type and comp.bind_api:
                                comp.bind_api = None
                                changed = True

            elif issue.code == "AUTH_MISSING_ROLES":
                design_roles = set(design.role_names())
                missing = design_roles - set(schema.auth.roles)
                if missing:
                    schema.auth.roles.extend(sorted(missing))
                    changed = True

        return changed

    # ---------- targeted regeneration ----------

    def _regenerate_layer(self, layer: str, design: AppDesign, schema: FullAppSchema, issues: List[ValidationIssue]):
        feedback = "\n".join(f"- [{i.code}] {i.message}" for i in issues if i.layer in (layer, "cross-layer"))
        extra_note = (
            "IMPORTANT: a previous version of this layer failed validation with these "
            f"issues, fix them in this regeneration:\n{feedback}\n"
        )

        prompts = {
            "db": (DB_SYSTEM_PROMPT, schema.db, "DBSchema"),
            "api": (API_SYSTEM_PROMPT, schema.api, "APISchema"),
            "ui": (UI_SYSTEM_PROMPT, schema.ui, "UISchema"),
            "auth": (AUTH_SYSTEM_PROMPT, schema.auth, "AuthSchema"),
        }
        base_prompt, current_obj, label = prompts[layer]
        full_system = base_prompt + "\n" + extra_note
        obj, err, att, ms = self.generator._gen(
            design, full_system, type(current_obj), extra=f"Produce the corrected {label} JSON."
        )
        return layer, obj, err, att, ms

    # ---------- main entry point ----------

    def run(self, schema: FullAppSchema, design: AppDesign) -> Tuple[FullAppSchema, List[ValidationIssue], dict]:
        """
        Returns (final_schema, remaining_issues, retry_counts_per_layer).
        Mutates a deep copy of `schema`, never the caller's object.
        """
        current = deepcopy(schema)
        retries = {"db": 0, "api": 0, "ui": 0, "auth": 0}

        for round_num in range(1, MAX_REFINE_ROUNDS + 1):
            issues = validate_full_schema(current, design)
            if not has_blocking_errors(issues):
                return current, issues, retries

            # 1. deterministic auto-repair pass (cheap, do this first every round)
            self._auto_repair(current, design, issues)
            issues = validate_full_schema(current, design)
            if not has_blocking_errors(issues):
                return current, issues, retries

            # 2. figure out which layers still have unrepairable blocking errors
            broken_layers = {i.layer for i in issues if i.severity == "error" and not i.auto_repairable}
            broken_layers.discard("cross-layer")  # cross-layer errors get attributed to api by convention
            if not broken_layers and any(i.layer == "cross-layer" for i in issues):
                broken_layers.add("api")
            if not broken_layers:
                return current, issues, retries  # nothing more we can automatically do

            for layer in broken_layers:
                if retries[layer] >= MAX_REFINE_ROUNDS:
                    continue
                layer_name, obj, err, att, ms = self._regenerate_layer(layer, design, current, issues)
                retries[layer_name] += 1
                if obj is not None:
                    setattr(current, layer_name, obj)

        final_issues = validate_full_schema(current, design)
        return current, final_issues, retries


def refine_schema(schema: FullAppSchema, design: AppDesign):
    return Refiner().run(schema, design)