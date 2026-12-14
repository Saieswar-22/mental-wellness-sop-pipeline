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
        missing: list[str] = list(context.get("missing_information") or [])
        optional_missing: list[str] = list(context.get("optional_missing_fields") or [])
        contradictions: list[str] = list(context.get("contradictory_fields") or [])
        questions: list[str] = []
        escalation_triggered = bool(context.get("escalation_triggered"))

        # Standalone provider contract fallback when invoked directly without IntakeAgent context.
        if not missing and (scenario == "missing_info" or "missing_info" in prompt.lower()):
            missing.extend(["reported_at_text", "location_context"])
            questions.append("Please specify approximate time and location context.")
        if not contradictions and scenario == "contradictory":
            contradictions.append(
                "Reported immediate safety concern conflicts with narrative summary."
            )
            questions.append("Please clarify whether an immediate concern was reported.")

        findings = ["Supplied fields normalized without inferring unstated facts."]
        if escalation_triggered:
            esc_facts = ", ".join(str(x) for x in (context.get("escalation_facts") or []))
            findings.append(
                f"Explicit escalation trigger detected ({esc_facts or 'supplied_record'})."
            )
        if optional_missing and not missing:
            findings.append(
                f"Optional context fields omitted without blocking: {', '.join(optional_missing)}."
            )

        excluded_meta_keys = {
            "scenario",
            "escalation_triggered",
            "escalation_facts",
            "missing_information",
            "optional_missing_fields",
            "contradictory_fields",
        }
        return {
            "agent_name": "intake",
            "status": (
                AgentExecutionStatus.NEEDS_INPUT.value
                if (missing or contradictions)
                else AgentExecutionStatus.COMPLETED.value
            ),
            "summary": "[SIMULATED MOCK OUTPUT] Structured incident intake completed.",
            "findings": findings,
            "missing_information": missing,
            "optional_missing_fields": optional_missing,
            "warnings": contradictions,
            "source_references": [],
            "requires_human_review": bool(missing or contradictions or escalation_triggered),
            "provider": self.provider_mode.value,
            "model": self.model_name,
            "is_simulated": True,
            "normalized_fields": {
                str(k): str(v)
                for k, v in sorted(context.items())
                if k not in excluded_meta_keys and v is not None
            },
            "contradictory_fields": contradictions,
            "clarification_questions": questions,
        }

    def _mock_triage(
        self, prompt: str, context: dict[str, Any], scenario: str
    ) -> dict[str, Any]:
        _ = prompt
        urgent = (
            scenario == "immediate_concern"
            or bool(context.get("escalation_triggered"))
            or bool(context.get("immediate_safety_concern_reported"))
            or context.get("deterministic_urgency_level")
            == "level_1_immediate_human_attention"
        )
        missing_info = list(context.get("missing_information") or [])
        if urgent:
            missing_info = [
                f for f in missing_info if f != "immediate_safety_concern_reported"
            ]
        contradictory = list(context.get("contradictory_fields") or [])
        deterministic_level = str(
            context.get("deterministic_urgency_level")
            or (
                "level_1_immediate_human_attention"
                if urgent
                else (
                    "level_4_insufficient_information"
                    if (missing_info or contradictory)
                    else "level_3_routine_support_coordination"
                )
            )
        )
        urgency_labels = {
            "level_1_immediate_human_attention": "LEVEL 1 — IMMEDIATE HUMAN ATTENTION",
            "level_2_prompt_human_follow_up": "LEVEL 2 — PROMPT HUMAN FOLLOW-UP",
            "level_3_routine_support_coordination": "LEVEL 3 — ROUTINE SUPPORT COORDINATION",
            "level_4_insufficient_information": "LEVEL 4 — INSUFFICIENT INFORMATION",
        }
        actual_facts = list(context.get("triggering_facts") or [])
        if not actual_facts:
            if context.get("immediate_safety_concern_reported") is True:
                actual_facts = ["immediate_safety_concern_reported=True"]
            elif urgent:
                actual_facts = ["explicit_escalation_trigger=True"]
            elif context.get("incident_category"):
                actual_facts = [f"incident_category={context['incident_category']}"]
            else:
                actual_facts = ["contract_fallback=True"]
        flags = list(context.get("deterministic_flags") or [])
        if not flags:
            flag_specs: list[tuple[str, str, str, list[str]]] = []
            if urgent:
                flag_specs.append(
                    (
                        "OP-URG-01",
                        "Immediate procedural coordinator escalation",
                        "immediate_coordination",
                        actual_facts,
                    )
                )
            if missing_info or contradictory:
                inc_facts: list[str] = []
                if missing_info:
                    inc_facts.append(f"missing_information={','.join(missing_info)}")
                if contradictory:
                    inc_facts.append(f"contradictory_fields_count={len(contradictory)}")
                flag_specs.append(
                    (
                        "OP-INC-01",
                        "Incomplete or contradictory intake fields",
                        "elevated",
                        inc_facts,
                    )
                )
            if context.get("incident_category") in {
                "distress_report",
                "crisis_escalation",
                "acute_distress",
                "urgent_welfare_check",
            }:
                flag_specs.append(
                    (
                        "OP-CAT-01",
                        "Elevated operational category coordination",
                        "elevated",
                        [f"incident_category={context.get('incident_category')}"],
                    )
                )
            if str(context.get("support_requested") or "").strip():
                flag_specs.append(
                    (
                        "OP-SUP-01",
                        "Support or referral coordination requested",
                        "routine",
                        ["support_requested_provided=True"],
                    )
                )
            if not flag_specs:
                flag_specs.append(
                    (
                        "OP-STD-01",
                        "Standard procedural review queue",
                        "routine",
                        actual_facts,
                    )
                )
            flags = [
                {
                    "code": code,
                    "label": label,
                    "urgency_level": u_level,
                    "triggering_facts": facts_list,
                    "rationale": (
                        "[SIMULATED MOCK OUTPUT] Non-clinical operational rubric rule applied to supplied incident facts."
                    ),
                }
                for code, label, u_level, facts_list in flag_specs
            ]
        concern_category = str(context.get("incident_category") or "general_support")
        indicators = list(
            context.get("operational_indicators")
            or [f"Reported category: {concern_category}"]
        )
        routing_action = str(
            context.get("deterministic_routing_action")
            or (
                "Escalate immediately to authorized human duty coordinator under approved escalation policy."
                if deterministic_level == "level_1_immediate_human_attention"
                else "Queue for mandatory human review and routine support coordination."
            )
        )
        rationale = str(
            context.get("deterministic_rationale")
            or "[SIMULATED MOCK OUTPUT] Operational routing determined from supplied intake indicators only."
        )
        uncertainty_text = str(
            context.get("deterministic_uncertainty")
            or "[SIMULATED MOCK OUTPUT] Provisional non-clinical routing only; mandatory human verification required."
        )
        return {
            "agent_name": "triage",
            "status": AgentExecutionStatus.COMPLETED.value,
            "summary": "[SIMULATED MOCK OUTPUT] Non-clinical operational rubric evaluated.",
            "findings": [f"Applied rubric-v1 ({len(flags)} operational flag)."],
            "missing_information": missing_info,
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
            "concern_assessment": {
                "concern_category": concern_category,
                "operational_indicators": indicators,
                "urgency_level": deterministic_level,
                "urgency_label": urgency_labels.get(
                    deterministic_level, "LEVEL 3 — ROUTINE SUPPORT COORDINATION"
                ),
                "information_gaps": missing_info,
                "contradictions": contradictory,
                "recommended_routing_action": routing_action,
                "recommendation_rationale": rationale,
                "sop_citations": [],
                "uncertainty_explanation": uncertainty_text,
                "requires_human_review": True,
                "escalation_required": bool(
                    urgent or deterministic_level == "level_1_immediate_human_attention"
                ),
                "assessment_version": "concern-assessment-v1",
            },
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
        _ = prompt
        retrieved_ids = [
            str(sop_id).strip()
            for sop_id in (context.get("retrieved_sop_ids") or [])
            if str(sop_id).strip()
        ]
        no_match = scenario == "no_sop_match" or not retrieved_ids
        escalation_required = bool(context.get("escalation_required"))
        contradictions = list(context.get("contradictory_fields") or [])
        missing_info = list(context.get("missing_information") or [])
        category = str(context.get("incident_category") or "support_coordination")

        if escalation_required:
            action = (
                f"Coordinate immediate human attention for {category} under approved "
                "escalation policy and route record to Reviewer."
            )
        else:
            action = (
                f"Verify supplied {category} intake details and route case to authorized Reviewer."
            )

        retrieved_passages = list(context.get("retrieved_sop_passages") or [])
        steps: list[dict[str, Any]] = []
        if not no_match and retrieved_passages:
            seen_sops: set[str] = set()
            for idx, passage in enumerate(retrieved_passages[:3], start=1):
                sop_code = str(passage.get("sop_id") or "").strip()
                if not sop_code or sop_code in seen_sops:
                    continue
                seen_sops.add(sop_code)
                sec_num = passage.get("section_number") or ""
                sec_title = passage.get("section_title") or "Procedure"
                sec_label = f"Sec. {sec_num} ({sec_title})" if sec_num else sec_title
                step_role = (
                    "Duty Coordinator"
                    if escalation_required and idx == 1
                    else "Incident Operator"
                )
                steps.append(
                    {
                        "step_number": len(steps) + 1,
                        "action": (
                            f"Follow {sop_code} {sec_label} guidance for {category} "
                            f"and prepare human verification record."
                        ),
                        "responsible_role": step_role,
                        "is_source_backed": True,
                        "citation_sop_ids": [sop_code],
                        "gap_note": None,
                    }
                )
        if not steps:
            steps.append(
                {
                    "step_number": 1,
                    "action": action,
                    "responsible_role": "Duty Coordinator" if escalation_required else "Incident Operator",
                    "is_source_backed": not no_match,
                    "citation_sop_ids": [] if no_match else retrieved_ids,
                    "gap_note": (
                        "No published SOP match supplied."
                        if no_match
                        else None
                    ),
                }
            )

        return {
            "agent_name": "response_planning",
            "status": AgentExecutionStatus.COMPLETED.value,
            "summary": (
                "[SIMULATED MOCK OUTPUT] Proposed procedural steps prepared for human review."
            ),
            "findings": [
                "Draft proposal only; requires human reviewer authorization.",
                *(
                    ["Immediate human escalation flagged in proposal."]
                    if escalation_required
                    else []
                ),
            ],
            "missing_information": (
                ["Published SOP grounding unavailable for this scenario."]
                if no_match
                else missing_info
            ),
            "warnings": [
                "Simulated output must be reviewed by an authorized Reviewer.",
                *contradictions,
            ],
            "source_references": [],
            "requires_human_review": True,
            "provider": self.provider_mode.value,
            "model": self.model_name,
            "is_simulated": True,
            "proposed_steps": steps,
            "information_gaps": [*missing_info, *contradictions],
            "assumptions": ["Simulated mock provider response."],
            "uncertainty_notes": ["Human verification mandatory before finalization."],
        }

    def _mock_audit(
        self, prompt: str, context: dict[str, Any], scenario: str
    ) -> dict[str, Any]:
        _ = prompt
        citations_ok = bool(context.get("citations_verified", scenario != "no_sop_match"))
        only_pub = bool(context.get("only_published_sops_used", True))
        review_ok = bool(context.get("human_review_verified", False))
        return {
            "agent_name": "audit",
            "status": AgentExecutionStatus.COMPLETED.value,
            "summary": "[SIMULATED MOCK OUTPUT] Workflow completeness audit completed.",
            "findings": ["Simulated audit checks executed against workflow context."],
            "missing_information": [],
            "warnings": [],
            "source_references": [],
            "requires_human_review": not review_ok,
            "provider": self.provider_mode.value,
            "model": self.model_name,
            "is_simulated": True,
            "workflow_complete": citations_ok and only_pub,
            "citations_verified": citations_ok,
            "only_published_sops_used": only_pub,
            "human_review_verified": review_ok,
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
