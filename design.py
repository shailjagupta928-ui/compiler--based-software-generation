"""
Stage 2: System Design Layer
IntentModel -> AppDesign (entities w/ fields & relations, pages, flows, roles, business rules)

This stage is deliberately the ONLY place entity fields and relations get
invented. Stage 3 (schema.py) is forbidden from inventing new entities or
fields of its own — it just projects AppDesign into UI/API/DB/Auth shapes.
That constraint is what makes cross-layer consistency checkable later.
"""

from __future__ import annotations
from models.intent_model import IntentModel
from models.design_model import AppDesign
from llm_client import LLMClient, timed

SYSTEM_PROMPT = """You are the System Design stage of a natural-language-to-app compiler.

You receive a structured IntentModel (entities, features, roles, flags) and must
produce an AppDesign: the single source of truth for entity shapes, pages, flows,
and business rules that every later stage (UI/API/DB/Auth) will be projected from.

Rules:
- For every entity in the intent, define realistic fields (name + logical type:
  string|int|float|bool|date|datetime|enum|relation) and required-ness. Include an
  implicit reasonable field set even if the original prompt didn't spell out fields
  (e.g. a "Contact" entity needs at least name, email, phone, owner).
- Use `relations` on an entity to reference OTHER entity names by exact string match
  (case-sensitive) to entities you defined elsewhere in this same AppDesign.
- Define one page per major feature/entity combination, with `roles_allowed` drawn
  ONLY from the roles in the intent (plus "admin" and "user" as safe defaults if the
  intent's roles list is empty).
- Encode role-based and premium-gating logic as plain-language strings in
  `business_rules`, e.g. "Only role 'admin' can access the Analytics page" or
  "Endpoint that exports contacts requires an active premium subscription".
- Do not contradict the intent: if payment_required is false, do not invent a
  business rule that requires payment.
- Keep entity, page, and role names internally consistent (exact string matches) —
  this object will be machine-validated downstream for exactly that.
"""


class SystemDesigner:
    def __init__(self, client: LLMClient | None = None):
        self.client = client or LLMClient()

    def run(self, intent: IntentModel) -> tuple[AppDesign | None, list[str], int, int]:
        user_prompt = (
            "IntentModel (JSON):\n"
            f"{intent.model_dump_json(indent=2)}\n\n"
            "Produce the AppDesign JSON derived strictly from this intent. "
            "Reuse intent.entities and intent.roles names verbatim where applicable."
        )
        (result, ms) = timed(
            self.client.generate_structured, SYSTEM_PROMPT, user_prompt, AppDesign
        )
        obj, errors, attempts = result
        return obj, errors, attempts, ms


def design_app(intent: IntentModel, client: LLMClient | None = None):
    return SystemDesigner(client).run(intent)