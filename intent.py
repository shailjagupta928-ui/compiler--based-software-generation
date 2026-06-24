"""
Stage 1: Intent Extraction
raw natural-language prompt -> IntentModel

This stage owns the "Failure Handling" requirement for VAGUE / UNDERSPECIFIED
prompts: rather than guessing silently, the model is instructed to either
(a) make a documented assumption, or (b) raise a clarification question.
We never let a vague prompt pass through as if it were precise.
"""

from __future__ import annotations
from models.intent_model import IntentModel
from llm_client import LLMClient, timed

SYSTEM_PROMPT = """You are the Intent Extraction stage of a natural-language-to-app compiler.

Your ONLY job: read a free-text product request and convert it into a structured
IntentModel. You do NOT design the UI, API, or database here — only intent.

Rules:
- Identify the app_type (CRM, E-commerce, Booking, Internal tool, Social, etc).
- Identify core domain entities as singular nouns (e.g. "Contact", not "contacts").
- Identify features as short, distinct, non-overlapping items.
- Identify roles explicitly mentioned or clearly implied (e.g. "admins can see
  analytics" implies a role "admin" with permission to view analytics).
- auth_required should be true unless the prompt clearly describes a fully public,
  read-only app with no accounts.
- payment_required should be true if any premium/paid/subscription/billing concept
  is mentioned.
- If the prompt is vague, conflicting, or underspecified:
    * If you can make a SAFE, COMMON-SENSE default, do so and add a one-line entry
      to `assumptions` explaining exactly what you assumed and why.
    * If the ambiguity is significant enough that any assumption would likely be
      wrong (e.g. totally unclear business domain), add a precise question to
      `clarifications_needed` instead of guessing.
    * Lower `confidence` (0.0-1.0) the more you had to guess.
- Never leave entities, features, or roles empty for a real product prompt — that
  is a sign you under-extracted, not a sign the prompt was empty.
"""


class IntentExtractor:
    def __init__(self, client: LLMClient | None = None):
        self.client = client or LLMClient()

    def run(self, raw_prompt: str) -> tuple[IntentModel | None, list[str], int, int]:
        user_prompt = (
            f'User product request:\n"""{raw_prompt}"""\n\n'
            "Extract this into the IntentModel JSON. Remember `raw_prompt` field "
            "must be exactly the text above."
        )
        (result, ms) = timed(
            self.client.generate_structured, SYSTEM_PROMPT, user_prompt, IntentModel
        )
        obj, errors, attempts = result
        if obj is not None:
            # belt-and-suspenders: make sure raw_prompt always matches input even
            # if the model paraphrased it
            obj.raw_prompt = raw_prompt
        return obj, errors, attempts, ms


def extract_intent(raw_prompt: str, client: LLMClient | None = None):
    """Convenience function for one-off calls / tests."""
    return IntentExtractor(client).run(raw_prompt)