"""Deterministic offline mock LLM provider (mandatory default mode)."""

from __future__ import annotations

import json
import time
from typing import Any, Optional, Type

from pydantic import BaseModel

from app.providers.base import (
    LLMProvider,
    LLMResponse,
    SchemaT,
    compute_prompt_hash,
    parse_and_validate_json,
)
from app.schemas.common import AgentExecutionStatus, ProviderMode


class DeterministicMockProvider(LLMProvider):
    """Deterministic, zero-credential, offline-capable LLM provider.

    Outputs are always explicitly marked as simulated (`is_simulated=True`,
    `provider=ProviderMode.MOCK`) and produce identical responses for identical
    inputs.
    """

    provider_mode = ProviderMode.MOCK
    model_name = "deterministic-v1"
    is_simulated = True

    def generate(
        self,
        prompt: str,
        *,
        response_schema: Optional[Type[SchemaT] | dict[str, Any]] = None,
        system_prompt: Optional[str] = None,
        task_type: str = "general",
        context: Optional[dict[str, Any]] = None,
        temperature: float = 0.0,
        max_tokens: int = 1200,
    ) -> LLMResponse:
        start = time.perf_counter()
        ctx = dict(context or {})
        prompt_hash = compute_prompt_hash(prompt, system_prompt)

        payload = self._build_deterministic_payload(
            prompt=prompt,
            task_type=task_type,
            context=ctx,
            response_schema=response_schema,
            prompt_hash=prompt_hash,
        )
        raw_text = json.dumps(payload, sort_keys=True)
        validated_data = parse_and_validate_json(raw_text, response_schema=response_schema)
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)

        return LLMResponse(
            data=validated_data,
            raw_text=raw_text,
            provider=self.provider_mode,
            model=self.model_name,
            is_simulated=True,
            latency_ms=elapsed_ms,
            prompt_hash=prompt_hash,
        )

    def _build_deterministic_payload(
        self,
        *,
        prompt: str,
        task_type: str,
        context: dict[str, Any],
        response_schema: Optional[Type[BaseModel] | dict[str, Any]],
        prompt_hash: str,
    ) -> dict[str, Any]:
        """Build repeatable structured output tailored to task_type or schema."""
        scenario = str(context.get("scenario", "")).strip().lower()
        normalized_task = task_type.strip().lower()

        if normalized_task == "intake":
            return self._mock_intake(prompt, context, scenario)
        if normalized_task == "triage":
            return self._mock_triage(prompt, context, scenario)
        if normalized_task == "sop_retrieval":
            return self._mock_retrieval(prompt, context, scenario)
        if normalized_task == "response_planning":
            return self._mock_response_planning(prompt, context, scenario)
        if normalized_task == "audit":
            return self._mock_audit(prompt, context, scenario)

        return self._mock_generic_from_schema(
            prompt=prompt,
            context=context,
            response_schema=response_schema,
            prompt_hash=prompt_hash,
        )

    def _mock_intake(
        self, prompt: str, context: dict[str, Any], scenario: str
    ) -> dict[str, Any]:
        missing: list[str] = []
        contradictions: list[str] = []
        questions: list[str] = []

        if scenario == "missing_info" or "missing_info" in prompt.lower():
            missing.extend(["reported_at_text", "location_context"])
            questions.append("Please specify approximate time and location context.")
        if scenario == "contradictory":
            contradictions.append(
                "Reported immediate safety concern conflicts with narrative summary."
            )
            questions.append("Please clarify whether an immediate concern was reported.")

        return {
            "agent_name": "intake",
            "status": (
                AgentExecutionStatus.NEEDS_INPUT.value
                if (missing or contradictions)
                else AgentExecutionStatus.COMPLETED.value
            ),
            "summary": "[SIMULATED MOCK OUTPUT] Structured incident intake completed.",
            "findings": [
                "Supplied fields normalized without inferring unstated facts."
            ],
            "missing_information": missing,
            "warnings": contradictions,
            "source_references": [],
            "requires_human_review": bool(missing or contradictions),
            "provider": self.provider_mode.value,
            "model": self.model_name,
            "is_simulated": True,
            "normalized_fields": {
                str(k): str(v)
                for k, v in sorted(context.items())
                if k != "scenario" and v is not None
            },
            "contradictory_fields": contradictions,
            "clarification_questions": questions,
        }

    def _mock_triage(
        self, prompt: str, context: dict[str, Any], scenario: str
    ) -> dict[str, Any]:
        urgent = (
            scenario == "immediate_concern"
            or bool(context.get("immediate_safety_concern_reported"))
            or "immediate" in prompt.lower()
        )
        flags = [
            {
                "code": "OP-URG-01" if urgent else "OP-STD-01",
                "label": (
                    "Immediate procedural coordinator escalation"
                    if urgent
                    else "Standard procedural review queue"
                ),
                "urgency_level": "immediate_coordination" if urgent else "routine",
                "triggering_facts": [
                    f"immediate_safety_concern_reported={urgent}"
                ],
                "rationale": (
                    "[SIMULATED MOCK OUTPUT] Non-clinical operational rubric rule applied."
                ),
            }
        ]
        return {
            "agent_name": "triage",
            "status": AgentExecutionStatus.COMPLETED.value,
            "summary": "[SIMULATED MOCK OUTPUT] Non-clinical operational rubric evaluated.",
            "findings": [f"Applied rubric-v1 ({len(flags)} operational flag)."],
            "missing_information": [],
            "warnings": [],
            "source_references": [],
            "requires_human_review": True,
            "provider": self.provider_mode.value,
            "model": self.model_name,
            "is_simulated": True,
            "rubric_version": "rubric-v1",
            "operational_flags": flags,
            "uncertainty_reasons": (
                ["Simulated mock rubric evaluation requires human confirmation."]
            ),
        }

    def _mock_retrieval(
        self, prompt: str, context: dict[str, Any], scenario: str
    ) -> dict[str, Any]:
        no_match = scenario == "no_sop_match"
        passages = [] if no_match else context.get("supplied_passages", [])
        return {
            "agent_name": "sop_retrieval",
            "status": AgentExecutionStatus.COMPLETED.value,
            "summary": (
                "[SIMULATED MOCK OUTPUT] No relevant published SOP passages found."
                if no_match or not passages
                else f"[SIMULATED MOCK OUTPUT] Retrieved {len(passages)} published passage(s)."
            ),
            "findings": [],
            "missing_information": (
                ["No matching published SOP passage found."]
                if no_match or not passages
                else []
            ),
            "warnings": [],
            "source_references": [],
            "requires_human_review": True,
            "provider": self.provider_mode.value,
            "model": self.model_name,
            "is_simulated": True,
            "query_used": prompt[:200],
            "passages": passages,
            "no_relevant_source": bool(no_match or not passages),
            "index_version": "mock-index-v1",
        }

    def _mock_response_planning(
        self, prompt: str, context: dict[str, Any], scenario: str
    ) -> dict[str, Any]:
        return {
            "agent_name": "response_planning",
            "status": AgentExecutionStatus.COMPLETED.value,
            "summary": (
                "[SIMULATED MOCK OUTPUT] Proposed procedural steps prepared for human review."
            ),
            "findings": ["Draft proposal only; requires human reviewer authorization."],
            "missing_information": (
                ["Published SOP grounding unavailable for this scenario."]
                if scenario == "no_sop_match"
                else []
            ),
            "warnings": ["Simulated output must be reviewed by an authorized Reviewer."],
            "source_references": [],
            "requires_human_review": True,
            "provider": self.provider_mode.value,
            "model": self.model_name,
            "is_simulated": True,
            "proposed_steps": [
                {
                    "step_number": 1,
                    "action": "Verify intake details and route case to authorized Reviewer.",
                    "responsible_role": "Incident Operator",
                    "is_source_backed": scenario != "no_sop_match",
                    "citation_sop_ids": [] if scenario == "no_sop_match" else ["MW-001"],
                    "gap_note": (
                        "No published SOP match supplied."
                        if scenario == "no_sop_match"
                        else None
                    ),
                }
            ],
            "information_gaps": [],
            "assumptions": ["Simulated mock provider response."],
            "uncertainty_notes": ["Human verification mandatory before finalization."],
        }

    def _mock_audit(
        self, prompt: str, context: dict[str, Any], scenario: str
    ) -> dict[str, Any]:
        return {
            "agent_name": "audit",
            "status": AgentExecutionStatus.COMPLETED.value,
            "summary": "[SIMULATED MOCK OUTPUT] Workflow completeness audit completed.",
            "findings": ["Simulated audit checks executed."],
            "missing_information": [],
            "warnings": [],
            "source_references": [],
            "requires_human_review": True,
            "provider": self.provider_mode.value,
            "model": self.model_name,
            "is_simulated": True,
            "workflow_complete": True,
            "citations_verified": scenario != "no_sop_match",
            "only_published_sops_used": True,
            "human_review_verified": bool(context.get("human_review_verified", False)),
            "checks_passed": ["schema_validated", "mock_provider_labeled"],
            "checks_failed": [],
        }

    def _mock_generic_from_schema(
        self,
        *,
        prompt: str,
        context: dict[str, Any],
        response_schema: Optional[Type[BaseModel] | dict[str, Any]],
        prompt_hash: str,
    ) -> dict[str, Any]:
        base = {
            "simulated": True,
            "provider": self.provider_mode.value,
            "model": self.model_name,
            "prompt_hash": prompt_hash,
            "summary": f"[SIMULATED MOCK OUTPUT] Deterministic response for prompt {prompt_hash}.",
            "echo_context_keys": sorted(str(k) for k in context.keys()),
        }
        if isinstance(response_schema, dict):
            for req_key in response_schema.get("required", []):
                base.setdefault(req_key, f"mock_{req_key}")
        elif isinstance(response_schema, type) and issubclass(response_schema, BaseModel):
            for field_name, field_info in response_schema.model_fields.items():
                if field_info.is_required() and field_name not in base:
                    annotation = field_info.annotation
                    if annotation is bool:
                        base[field_name] = False
                    elif annotation is int:
                        base[field_name] = 1
                    elif annotation is float:
                        base[field_name] = 0.0
                    elif getattr(annotation, "__origin__", None) is list:
                        base[field_name] = []
                    elif getattr(annotation, "__origin__", None) is dict:
                        base[field_name] = {}
                    else:
                        base[field_name] = f"mock_{field_name}"
        return base
