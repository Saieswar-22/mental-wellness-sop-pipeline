"""Optional Groq LLM provider using environment-configured credentials."""

from __future__ import annotations

import json
import time
from typing import Any, Optional, Type

import httpx

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.providers.base import (
    LLMProvider,
    LLMResponse,
    ProviderConfigurationError,
    ProviderError,
    ProviderRateLimitError,
    ProviderResponseValidationError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    SchemaT,
    compute_prompt_hash,
    parse_and_validate_json,
    strip_markdown_code_fences,
)
from app.schemas.agents import (
    AgentOutputEnvelope,
    AuditAgentOutput,
    ConcernAssessment,
    IntakeAgentOutput,
    ResponsePlanningAgentOutput,
    SOPRetrievalAgentOutput,
    TriageAgentOutput,
)
from app.schemas.common import AgentExecutionStatus, ProviderMode, SourceReference

logger = get_logger(__name__)

GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"


class GroqProvider(LLMProvider):
    """Groq API provider implementing the shared LLMProvider contract."""

    provider_mode = ProviderMode.GROQ
    is_simulated = False

    def __init__(
        self,
        settings: Optional[Settings] = None,
        *,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        self._settings = settings or get_settings()
        if not self._settings.groq_api_key or not self._settings.groq_api_key.strip():
            raise ProviderConfigurationError(
                "GROQ_API_KEY is required when LLM_PROVIDER=groq."
            )
        self._api_key = self._settings.groq_api_key.strip()
        self.model_name = self._settings.groq_model
        self._timeout = float(self._settings.groq_timeout_seconds)
        self._external_client = http_client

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
        prompt_hash = compute_prompt_hash(prompt, system_prompt)

        messages = self._build_messages(
            prompt=prompt,
            system_prompt=system_prompt,
            task_type=task_type,
            context=context,
            response_schema=response_schema,
        )
        request_body: dict[str, Any] = {
            "model": self.model_name,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }
        if "gpt-oss" in self.model_name.lower():
            request_body["reasoning_effort"] = "low"

        raw_response = self._post_chat_completions(request_body)
        raw_text = self._extract_message_content(raw_response)
        prepared_text = self._prepare_structured_payload(
            raw_text,
            response_schema=response_schema,
            prompt=prompt,
        )
        validated_data = parse_and_validate_json(
            prepared_text, response_schema=response_schema
        )
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)

        logger.info(
            "Groq provider generation completed",
            extra={
                "extra_data": {
                    "provider": self.provider_mode.value,
                    "model": self.model_name,
                    "task_type": task_type,
                    "prompt_hash": prompt_hash,
                    "latency_ms": elapsed_ms,
                }
            },
        )

        return LLMResponse(
            data=validated_data,
            raw_text=raw_text,
            provider=self.provider_mode,
            model=self.model_name,
            is_simulated=False,
            latency_ms=elapsed_ms,
            prompt_hash=prompt_hash,
        )

    def _build_schema_hint(
        self,
        response_schema: Optional[Type[SchemaT] | dict[str, Any]],
    ) -> str:
        """Build a concise JSON shape hint (saves prompt tokens on rate-limited Groq tiers)."""
        if isinstance(response_schema, type) and issubclass(
            response_schema, AgentOutputEnvelope
        ):
            fields = ", ".join(
                f"{name} (list[str])" if "list[str]" in str(f.annotation) else name
                for name, f in response_schema.model_fields.items()
                if name not in ("provider", "model", "is_simulated", "agent_name", "status")
            )
            extra_hint = ""
            if issubclass(response_schema, TriageAgentOutput):
                extra_hint = (
                    " Include concern_assessment={urgency_level (one of level_1_immediate_human_attention, "
                    "level_2_prompt_human_follow_up, level_3_routine_support_coordination, "
                    "level_4_insufficient_information), recommended_routing_action, "
                    "recommendation_rationale, uncertainty_explanation}."
                )
            elif issubclass(response_schema, ResponsePlanningAgentOutput):
                extra_hint = (
                    " Include proposed_steps=[{step_number: 1, action: str (strictly grounded in retrieved_sop_passages; "
                    "do not add extra un-cited Human Reviewer meta-steps when SOP passages exist), "
                    "responsible_role: str (human role such as 'Duty Coordinator', 'Incident Operator', or 'Human Reviewer', never 'AI assistant'), "
                    "is_source_backed: bool (true whenever grounded in retrieved_sop_passages), "
                    "citation_sop_ids: [str] (populate with exact codes from context.retrieved_sop_ids matching the step, [] only when passages lack coverage), "
                    "gap_note: str|null}]."
                )
            return (
                f"\nRequired JSON fields: summary (non-empty string), {fields}."
                " All array-of-string fields (such as findings, warnings) must contain plain strings, not objects."
                + extra_hint
            )
        if isinstance(response_schema, type):
            return "\nReturn valid JSON matching fields: " + ", ".join(
                response_schema.model_fields.keys()
            )
        if isinstance(response_schema, dict):
            req = response_schema.get("required") or list(
                (response_schema.get("properties") or {}).keys()
            )
            return "\nReturn valid JSON containing required keys: " + json.dumps(req)
        return ""

    def _build_messages(
        self,
        *,
        prompt: str,
        system_prompt: Optional[str],
        task_type: str,
        context: Optional[dict[str, Any]],
        response_schema: Optional[Type[SchemaT] | dict[str, Any]],
    ) -> list[dict[str, str]]:
        schema_hint = self._build_schema_hint(response_schema)

        sys_text = (
            (
                system_prompt
                or "You are a structured procedural assistant. Return only valid JSON."
            )
            + "\nReturn a single JSON object (no markdown wrappers), use lowercase snake_case "
            + "enum strings (status='completed', provider='groq'), include a non-empty 'summary' string."
            + schema_hint
        )

        user_content = prompt
        if context:
            user_content += "\n\nStructured context:\n" + json.dumps(context, default=str)

        return [
            {"role": "system", "content": f"[task={task_type}] {sys_text}"},
            {"role": "user", "content": user_content},
        ]

    def _post_chat_completions(self, body: dict[str, Any]) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        max_live_attempts = 3 if self._external_client is None else 1
        resp: httpx.Response | None = None
        for attempt in range(1, max_live_attempts + 1):
            try:
                if self._external_client is not None:
                    resp = self._external_client.post(
                        GROQ_CHAT_COMPLETIONS_URL,
                        headers=headers,
                        json=body,
                        timeout=self._timeout,
                    )
                else:
                    with httpx.Client(timeout=self._timeout) as client:
                        resp = client.post(
                            GROQ_CHAT_COMPLETIONS_URL,
                            headers=headers,
                            json=body,
                        )
            except httpx.TimeoutException as exc:
                raise ProviderTimeoutError(
                    f"Groq request timed out after {self._timeout}s."
                ) from exc
            except httpx.RequestError as exc:
                raise ProviderUnavailableError(
                    f"Unable to reach Groq API: {type(exc).__name__}."
                ) from exc

            if resp.status_code == 429 and attempt < max_live_attempts:
                retry_hdr = resp.headers.get("retry-after")
                try:
                    delay = float(retry_hdr) if retry_hdr else 3.0 * attempt
                except ValueError:
                    delay = 3.0 * attempt
                time.sleep(min(max(delay, 1.0), 8.0))
                continue
            break

        assert resp is not None
        if resp.status_code == 429:
            raise ProviderRateLimitError("Groq API rate limit exceeded (HTTP 429).")
        if resp.status_code >= 500:
            raise ProviderUnavailableError(
                f"Groq API upstream error (HTTP {resp.status_code})."
            )
        if resp.status_code in (401, 403):
            raise ProviderConfigurationError(
                f"Groq API rejected credentials (HTTP {resp.status_code})."
            )
        if resp.status_code >= 400:
            detail = _extract_safe_groq_error(resp)
            suffix = f": {detail}" if detail else "."
            raise ProviderError(
                f"Groq API returned client error (HTTP {resp.status_code}){suffix}"
            )

        try:
            data = resp.json()
        except ValueError as exc:
            raise ProviderResponseValidationError(
                "Groq API response body was not valid JSON."
            ) from exc

        if not isinstance(data, dict):
            raise ProviderResponseValidationError(
                "Groq API response JSON root must be an object."
            )
        return data

    @staticmethod
    def _extract_message_content(raw_response: dict[str, Any]) -> str:
        choices = raw_response.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ProviderResponseValidationError(
                "Groq response missing non-empty 'choices' array."
            )
        first = choices[0]
        if not isinstance(first, dict):
            raise ProviderResponseValidationError("Groq choice entry must be an object.")
        message = first.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise ProviderResponseValidationError(
                "Groq response choice missing 'message.content' string."
            )
        return message["content"]

    def _prepare_structured_payload(
        self,
        raw_text: str,
        *,
        response_schema: Optional[Type[SchemaT] | dict[str, Any]],
        prompt: str,
    ) -> str:
        """Normalize envelope boilerplate on Groq agent outputs without masking invalid shapes."""
        if not (
            isinstance(response_schema, type)
            and issubclass(response_schema, AgentOutputEnvelope)
        ):
            return raw_text

        cleaned = strip_markdown_code_fences(raw_text)
        try:
            parsed = json.loads(cleaned)
        except ValueError:
            return raw_text

        if not isinstance(parsed, dict):
            return raw_text

        # Require at least a domain 'summary' so invalid shapes like {"wrong": "shape"} still fail validation.
        summary = parsed.get("summary")
        if not isinstance(summary, str) or not summary.strip():
            return raw_text

        normalized = dict(parsed)
        normalized["provider"] = ProviderMode.GROQ.value
        normalized["model"] = self.model_name
        normalized["is_simulated"] = False

        agent_field = response_schema.model_fields.get("agent_name")
        if agent_field is not None and agent_field.default is not None:
            normalized["agent_name"] = (
                agent_field.default.value
                if hasattr(agent_field.default, "value")
                else agent_field.default
            )

        raw_status = str(normalized.get("status") or "").strip().lower()
        valid_statuses = {s.value for s in AgentExecutionStatus}
        normalized["status"] = (
            raw_status if raw_status in valid_statuses else AgentExecutionStatus.COMPLETED.value
        )

        if "requires_human_review" not in normalized or not isinstance(
            normalized["requires_human_review"], bool
        ):
            normalized["requires_human_review"] = True

        _coerce_list_fields(
            normalized,
            (
                "findings",
                "missing_information",
                "warnings",
                "optional_missing_fields",
                "contradictory_fields",
                "clarification_questions",
                "uncertainty_reasons",
                "information_gaps",
                "assumptions",
                "uncertainty_notes",
                "checks_passed",
                "checks_failed",
            ),
        )

        if "source_references" in normalized:
            normalized["source_references"] = _sanitize_source_references(
                normalized.get("source_references")
            )

        if issubclass(response_schema, IntakeAgentOutput):
            raw_nf = normalized.get("normalized_fields")
            if isinstance(raw_nf, dict):
                normalized["normalized_fields"] = {
                    str(k): (v if isinstance(v, str) else json.dumps(v))
                    for k, v in raw_nf.items()
                    if v is not None
                }
            elif raw_nf is not None:
                normalized["normalized_fields"] = {}

        if issubclass(response_schema, AuditAgentOutput):
            for bfield in (
                "workflow_complete",
                "citations_verified",
                "only_published_sops_used",
                "human_review_verified",
            ):
                if bfield in normalized and not isinstance(normalized[bfield], bool):
                    normalized[bfield] = bool(normalized[bfield])

        if issubclass(response_schema, SOPRetrievalAgentOutput):
            if (
                not isinstance(normalized.get("query_used"), str)
                or not str(normalized.get("query_used")).strip()
            ):
                normalized["query_used"] = prompt.strip() or "sop retrieval query"
            # SOPRetrievalAgent replaces passages/references with verified FAISS retriever outputs.
            normalized["passages"] = []

        if issubclass(response_schema, ResponsePlanningAgentOutput):
            normalized["requires_human_review"] = True
            _sanitize_proposed_steps(normalized)

        if issubclass(response_schema, TriageAgentOutput):
            _sanitize_triage_payload(normalized, default_rationale=summary.strip())

        return json.dumps(normalized)


def _sanitize_source_references(raw_refs: Any) -> list[dict[str, Any]]:
    """Keep only schema-valid SourceReference dicts for downstream citation verification."""
    if not isinstance(raw_refs, list):
        return []
    valid_refs: list[dict[str, Any]] = []
    for ref in raw_refs:
        if isinstance(ref, dict):
            try:
                valid_refs.append(SourceReference.model_validate(ref).model_dump(mode="json"))
            except Exception:
                continue
    return valid_refs


def _extract_safe_groq_error(resp: httpx.Response) -> str:
    """Extract a concise non-secret error description from Groq error JSON."""
    try:
        body = resp.json()
    except ValueError:
        return ""
    if isinstance(body, dict) and isinstance(body.get("error"), dict):
        msg = body["error"].get("message")
        if isinstance(msg, str) and msg.strip():
            return msg.strip()[:240]
    return ""


def _coerce_list_fields(payload: dict[str, Any], field_names: tuple[str, ...]) -> None:
    """Replace null list fields and flatten dict items into plain strings cleanly."""
    for name in field_names:
        if name not in payload:
            continue
        val = payload[name]
        if val is None:
            payload[name] = []
        elif isinstance(val, list):
            cleaned: list[str] = []
            for item in val:
                if isinstance(item, str) and item.strip():
                    cleaned.append(item.strip())
                elif isinstance(item, dict):
                    parts = [str(v).strip() for v in item.values() if v is not None and str(v).strip()]
                    if parts:
                        cleaned.append(": ".join(parts))
                elif item is not None:
                    text = str(item).strip()
                    if text:
                        cleaned.append(text)
            payload[name] = cleaned


def _sanitize_proposed_steps(normalized: dict[str, Any]) -> None:
    """Normalize step numbering and defaults on LLM-proposed procedural steps."""
    raw_steps = normalized.get("proposed_steps")
    if not isinstance(raw_steps, list):
        return
    clean_steps: list[dict[str, Any]] = []
    for idx, step in enumerate(raw_steps, start=1):
        if not isinstance(step, dict):
            continue
        action = str(step.get("action") or "").strip()
        if not action:
            continue
        role = str(step.get("responsible_role") or "Incident Operator").strip() or "Incident Operator"
        step_num = step.get("step_number")
        if not isinstance(step_num, int) or step_num < 1:
            step_num = idx
        cits = step.get("citation_sop_ids")
        clean_steps.append(
            {
                "step_number": step_num,
                "action": action,
                "responsible_role": role,
                "is_source_backed": bool(step.get("is_source_backed", False)),
                "citation_sop_ids": [str(c) for c in cits] if isinstance(cits, list) else [],
                "gap_note": step.get("gap_note") if isinstance(step.get("gap_note"), str) else None,
            }
        )
    normalized["proposed_steps"] = clean_steps


_CONCERN_URGENCY_LABELS: dict[str, str] = {
    "level_1_immediate_human_attention": "LEVEL 1 — IMMEDIATE HUMAN ATTENTION",
    "level_2_prompt_human_follow_up": "LEVEL 2 — PROMPT HUMAN FOLLOW-UP",
    "level_3_routine_support_coordination": "LEVEL 3 — ROUTINE SUPPORT COORDINATION",
    "level_4_insufficient_information": "LEVEL 4 — INSUFFICIENT INFORMATION",
}


def _sanitize_triage_payload(normalized: dict[str, Any], *, default_rationale: str) -> None:
    """Sanitize optional LLM ConcernAssessment prose; TriageAgent enforces deterministic rules."""
    if not isinstance(normalized.get("operational_flags"), list):
        normalized["operational_flags"] = []
    else:
        normalized["operational_flags"] = [
            f
            for f in normalized["operational_flags"]
            if isinstance(f, dict) and {"code", "label", "urgency_level", "rationale"} <= set(f.keys())
        ]
    raw_ca = normalized.get("concern_assessment")
    if not isinstance(raw_ca, dict):
        return

    ca_copy = dict(raw_ca)
    _coerce_list_fields(
        ca_copy, ("operational_indicators", "information_gaps", "contradictions")
    )
    raw_lvl = str(ca_copy.get("urgency_level") or "").strip()
    label_to_level = {v.lower(): k for k, v in _CONCERN_URGENCY_LABELS.items()}
    if raw_lvl not in _CONCERN_URGENCY_LABELS:
        if raw_lvl.lower() in label_to_level:
            ca_copy["urgency_level"] = label_to_level[raw_lvl.lower()]
        else:
            matched = next(
                (
                    k
                    for k in _CONCERN_URGENCY_LABELS
                    if k in raw_lvl.lower() or f"level {k.split('_')[1]}" in raw_lvl.lower()
                ),
                None,
            )
            if matched:
                ca_copy["urgency_level"] = matched
    lvl = ca_copy.get("urgency_level")
    if lvl in _CONCERN_URGENCY_LABELS and not ca_copy.get("urgency_label"):
        ca_copy["urgency_label"] = _CONCERN_URGENCY_LABELS[lvl]
    ca_copy["requires_human_review"] = True
    ca_copy.setdefault("concern_category", "operational_concern")
    ca_copy.setdefault("recommended_routing_action", "Route to authorized human Reviewer.")
    ca_copy.setdefault("recommendation_rationale", default_rationale)
    ca_copy.setdefault(
        "uncertainty_explanation",
        "Provisional model summary pending deterministic verification.",
    )
    ca_copy["sop_citations"] = _sanitize_source_references(ca_copy.get("sop_citations"))
    try:
        ConcernAssessment.model_validate(ca_copy)
        normalized["concern_assessment"] = ca_copy
    except Exception:
        normalized["concern_assessment"] = None
