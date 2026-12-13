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
)
from app.schemas.common import ProviderMode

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

        raw_response = self._post_chat_completions(request_body)
        raw_text = self._extract_message_content(raw_response)
        validated_data = parse_and_validate_json(raw_text, response_schema=response_schema)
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

    def _build_messages(
        self,
        *,
        prompt: str,
        system_prompt: Optional[str],
        task_type: str,
        context: Optional[dict[str, Any]],
        response_schema: Optional[Type[SchemaT] | dict[str, Any]],
    ) -> list[dict[str, str]]:
        schema_hint = ""
        if isinstance(response_schema, type):
            schema_hint = (
                "\nReturn valid JSON matching this schema:\n"
                + json.dumps(response_schema.model_json_schema())
            )
        elif isinstance(response_schema, dict):
            schema_hint = "\nReturn valid JSON matching this schema:\n" + json.dumps(
                response_schema
            )

        sys_text = (
            system_prompt
            or "You are a structured procedural assistant. Return only valid JSON."
        ) + schema_hint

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
            raise ProviderError(
                f"Groq API returned client error (HTTP {resp.status_code})."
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
