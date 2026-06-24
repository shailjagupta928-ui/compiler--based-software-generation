"""
Shared LLM client used by every pipeline stage.
...
"""

from __future__ import annotations
import json
import os
import time
from typing import Type, TypeVar, Tuple

from pydantic import BaseModel, ValidationError
import anthropic

T = TypeVar("T", bound=BaseModel)

MODEL_NAME = os.environ.get("NL2APP_MODEL", "claude-sonnet-4-6")
MAX_REPAIR_ATTEMPTS = 3
MAX_RATE_LIMIT_RETRIES = 6
BASE_BACKOFF_SECONDS = 5  # start at 5s, doubles each retry


class LLMClient:
    def __init__(self, api_key: str | None = None):
        self.client = anthropic.Anthropic(api_key=api_key or os.environ.get("ANTHROPIC_API_KEY"))

    def _call(self, system: str, user: str) -> str:
        last_err = None
        for attempt in range(MAX_RATE_LIMIT_RETRIES):
            try:
                resp = self.client.messages.create(
                    model=MODEL_NAME,
                    max_tokens=4000,
                    temperature=0,
                    system=system,
                    messages=[{"role": "user", "content": user}],
                )
                return "".join(b.text for b in resp.content if b.type == "text").strip()
            except anthropic.RateLimitError as e:
                last_err = e
                wait = BASE_BACKOFF_SECONDS * (2 ** attempt)
                print(f"[rate limit] attempt {attempt + 1}/{MAX_RATE_LIMIT_RETRIES}, "
                      f"waiting {wait}s before retry...")
                time.sleep(wait)
            except anthropic.APIStatusError as e:
                # surface credit/billing errors immediately, don't retry those
                print(f"[api error] status={e.status_code} body={e.response.text[:300]}")
                raise
        raise RuntimeError(f"Still rate-limited after {MAX_RATE_LIMIT_RETRIES} retries") from last_err

    @staticmethod
    def _strip_fences(text: str) -> str:
        text = text.strip()
        if text.startswith("```"):
            text = text.split("```", 2)[1]
            if text.startswith("json"):
                text = text[4:]
            text = text.rsplit("```", 1)[0]
        return text.strip()

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        target_model: Type[T],
    ) -> Tuple[T | None, list[str], int]:
        schema_hint = json.dumps(target_model.model_json_schema(), indent=2)
        full_system = (
            f"{system_prompt}\n\n"
            "OUTPUT CONTRACT:\n"
            "- Respond with RAW JSON ONLY. No markdown fences, no prose, no explanation.\n"
            "- The JSON MUST validate against this JSON Schema:\n"
            f"{schema_hint}\n"
            "- Do not invent fields that aren't in the schema (no hallucinated fields).\n"
            "- Do not omit required fields.\n"
        )

        errors_log: list[str] = []
        current_user = user_prompt

        for attempt in range(1, MAX_REPAIR_ATTEMPTS + 1):
            raw = self._call(full_system, current_user)
            cleaned = self._strip_fences(raw)

            try:
                data = json.loads(cleaned)
            except json.JSONDecodeError as e:
                errors_log.append(f"attempt {attempt}: invalid JSON -> {e}")
                current_user = (
                    f"{user_prompt}\n\nYour previous reply was not valid JSON. "
                    f"Error: {e}. Return ONLY corrected raw JSON."
                )
                continue

            try:
                obj = target_model.model_validate(data)
                return obj, errors_log, attempt
            except ValidationError as e:
                errors_log.append(f"attempt {attempt}: schema validation failed -> {e}")
                current_user = (
                    f"{user_prompt}\n\nYour previous JSON failed schema validation with these "
                    f"errors:\n{e}\n\nReturn ONLY the corrected raw JSON, fixing exactly these "
                    "issues. Keep everything else the same."
                )
                continue

        return None, errors_log, MAX_REPAIR_ATTEMPTS


def timed(fn, *args, **kwargs):
    start = time.time()
    result = fn(*args, **kwargs)
    elapsed_ms = int((time.time() - start) * 1000)
    return result, elapsed_ms