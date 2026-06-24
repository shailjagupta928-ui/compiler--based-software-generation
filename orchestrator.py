"""
The compiler entrypoint: raw prompt -> PipelineResult.

Stage order is fixed and enforced here (Section 1 of the spec: multi-stage,
not a single prompt):
  1. intent.py   -> IntentModel
  2. design.py   -> AppDesign
  3. schema.py   -> FullAppSchema (4 sub-generations)
  4. refine.py   -> validated + repaired FullAppSchema

Each stage is given the chance to short-circuit with clarification questions
(Section 6: failure handling) before any further LLM spend happens.
"""

from __future__ import annotations
from models.schema_model import PipelineResult
from pipeline.intent import IntentExtractor
from pipeline.design import SystemDesigner
from pipeline.schema import SchemaGenerator
from pipeline.refine import Refiner
from pipeline.validator import validate_full_schema
from llm_client import LLMClient


class Pipeline:
    def __init__(self):
        client = LLMClient()
        self.intent_stage = IntentExtractor(client)
        self.design_stage = SystemDesigner(client)
        self.schema_stage = SchemaGenerator(client)
        self.refine_stage = Refiner(self.schema_stage)

    def run(self, raw_prompt: str, force_proceed_on_ambiguity: bool = True) -> PipelineResult:
        retries: dict = {}
        latency: dict = {}

        # Stage 1
        intent, errs, attempts, ms = self.intent_stage.run(raw_prompt)
        retries["intent"] = attempts
        latency["intent_ms"] = ms
        if intent is None:
            return self._fail(raw_prompt, "Stage 1 (Intent Extraction) failed", retries, latency)

        if intent.needs_human_clarification() and not force_proceed_on_ambiguity:
            return PipelineResult(
                success=False,
                app_name=intent.app_name or "unknown",
                schema={"ui": {"pages": []}, "api": {"endpoints": []}, "db": {"tables": []}, "auth": {"roles": []}},
                clarifications_needed=intent.clarifications_needed,
                assumptions=intent.assumptions,
                retries_per_stage=retries,
                latency_ms=latency,
            )

        # Stage 2
        design, errs, attempts, ms = self.design_stage.run(intent)
        retries["design"] = attempts
        latency["design_ms"] = ms
        if design is None:
            return self._fail(raw_prompt, "Stage 2 (System Design) failed", retries, latency, intent=intent)

        # Stage 3
        full_schema, gen_errors, gen_attempts, gen_latency = self.schema_stage.generate_all(design)
        retries.update({f"schema_{k}": v for k, v in gen_attempts.items()})
        latency.update(gen_latency)
        if full_schema is None:
            return self._fail(raw_prompt, "Stage 3 (Schema Generation) failed", retries, latency, intent=intent)

        # Stage 4
        final_schema, issues, refine_retries = self.refine_stage.run(full_schema, design)
        retries.update({f"refine_{k}": v for k, v in refine_retries.items()})

        success = not any(i.severity == "error" for i in issues)

        return PipelineResult(
            success=success,
            app_name=design.app_name,
            schema=final_schema,
            issues=issues,
            assumptions=intent.assumptions,
            clarifications_needed=intent.clarifications_needed,
            retries_per_stage=retries,
            latency_ms=latency,
        )

    @staticmethod
    def _fail(raw_prompt, reason, retries, latency, intent=None):
        from models.schema_model import ValidationIssue
        return PipelineResult(
            success=False,
            app_name=(intent.app_name if intent else "unknown"),
            schema={"ui": {"pages": []}, "api": {"endpoints": []}, "db": {"tables": []}, "auth": {"roles": []}},
            issues=[ValidationIssue(layer="cross-layer", severity="error", code="STAGE_FAILURE", message=reason)],
            assumptions=intent.assumptions if intent else [],
            clarifications_needed=intent.clarifications_needed if intent else [],
            retries_per_stage=retries,
            latency_ms=latency,
        )


def compile_prompt(raw_prompt: str) -> PipelineResult:
    return Pipeline().run(raw_prompt)