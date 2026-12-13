"""Shared LLM provider contract, request/response models, and exceptions."""

from __future__ import annotations

import hashlib
import json
from abc import ABC, abstractmethod
from typing import Any, Optional, Type, TypeVar

from pydantic import BaseModel, Field, ValidationError

from app.schemas.common import BaseSchema, ProviderMode

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class ProviderError(Exception):
    """Base error raised by LLM providers."""


class ProviderConfigurationError(ProviderError):
    """Raised when required provider settings or credentials are missing."""


class ProviderTimeoutError(ProviderError):
    """Raised when an external provider request times out."""


class ProviderRateLimitError(ProviderError):
    """Raised when an external provider rejects a request due to rate limits."""


class ProviderUnavailableError(ProviderError):
    """Raised when an external provider cannot be reached or returns 5xx."""


class ProviderResponseValidationError(ProviderError):
    """Raised when provider output is not valid JSON or fails schema validation."""


class LLMRequest(BaseSchema):
    """Normalized request passed to any LLMProvider implementation."""

    prompt: str = Field(..., min_length=1)
    system_prompt: Optional[str] = None
    task_type: str = Field(
        default="general",
        min_length=1,
        description="Logical stage hint (e.g. intake, triage, response_planning, audit)",
    )
    context: dict[str, Any] = Field(default_factory=dict)
    temperature: float = Field(default=0.0, ge=0.0, le=1.0)
    max_tokens: int = Field(default=1200, ge=64, le=8192)


class LLMResponse(BaseSchema):
    """Normalized, metadata-enriched response returned by any LLMProvider."""

    data: dict[str, Any]
    raw_text: str
    provider: ProviderMode
    model: str = Field(..., min_length=1)
    is_simulated: bool
    latency_ms: float = Field(default=0.0, ge=0.0)
    prompt_hash: str = Field(..., min_length=8)


def compute_prompt_hash(prompt: str, system_prompt: Optional[str] = None) -> str:
    """Compute a short deterministic SHA-256 digest for audit traceability."""
    digest = hashlib.sha256()
    digest.update((system_prompt or "").encode("utf-8"))
    digest.update(b"\n---\n")
    digest.update(prompt.encode("utf-8"))
    return digest.hexdigest()[:16]


def strip_markdown_code_fences(raw_text: str) -> str:
    """Strip optional ```json ... ``` wrappers from model text output."""
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def parse_and_validate_json(
    raw_text: str,
    response_schema: Optional[Type[SchemaT] | dict[str, Any]] = None,
) -> dict[str, Any]:
    """Parse JSON text and validate against a Pydantic model or JSON schema dict."""
    cleaned = strip_markdown_code_fences(raw_text)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ProviderResponseValidationError(
            f"Provider output was not valid JSON: {exc.msg}."
        ) from exc

    if not isinstance(parsed, dict):
        raise ProviderResponseValidationError(
            "Provider JSON output must be a JSON object."
        )

    if response_schema is None:
        return parsed

    if isinstance(response_schema, type) and issubclass(response_schema, BaseModel):
        try:
            validated = response_schema.model_validate(parsed)
        except ValidationError as exc:
            raise ProviderResponseValidationError(
                f"Provider output failed schema '{response_schema.__name__}': {exc}"
            ) from exc
        return validated.model_dump(mode="json")

    if isinstance(response_schema, dict):
        required_keys = response_schema.get("required", [])
        if isinstance(required_keys, list):
            missing = [key for key in required_keys if key not in parsed]
            if missing:
                raise ProviderResponseValidationError(
                    f"Provider output missing required keys: {', '.join(missing)}."
                )
        return parsed

    raise TypeError("response_schema must be a Pydantic BaseModel subclass, dict, or None.")


class LLMProvider(ABC):
    """Abstract base class implemented by Mock and Groq providers."""

    provider_mode: ProviderMode
    model_name: str
    is_simulated: bool

    @abstractmethod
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
        """Generate a structured response satisfying the shared provider contract."""

    def generate_model(
        self,
        request: LLMRequest,
        response_model: Type[SchemaT],
    ) -> tuple[SchemaT, LLMResponse]:
        """Generate and return both the typed Pydantic instance and LLMResponse."""
        response = self.generate(
            request.prompt,
            response_schema=response_model,
            system_prompt=request.system_prompt,
            task_type=request.task_type,
            context=request.context,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
        )
        return response_model.model_validate(response.data), response
