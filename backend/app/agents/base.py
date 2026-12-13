"""Base agent interface built on top of Phase 2 LLMProvider."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Generic, Type, TypeVar

from pydantic import BaseModel

from app.providers.base import LLMProvider, LLMRequest, LLMResponse, ProviderError
from app.schemas.agents import AgentOutputEnvelope
from app.schemas.common import AgentName

InputT = TypeVar("InputT", bound=BaseModel)
OutputT = TypeVar("OutputT", bound=AgentOutputEnvelope)


class AgentExecutionError(RuntimeError):
    """Raised when an agent cannot complete execution."""

    def __init__(self, agent_name: AgentName, message: str, cause: Exception | None = None) -> None:
        super().__init__(message)
        self.agent_name = agent_name
        self.cause = cause


class BaseAgent(ABC, Generic[InputT, OutputT]):
    """Shared contract for the five specialized pipeline agents."""

    agent_name: AgentName
    output_model: Type[OutputT]
    system_prompt: str

    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider

    @abstractmethod
    def run(self, agent_input: InputT) -> OutputT:
        """Execute this agent synchronously and return a validated output schema."""

    def _invoke_provider(
        self,
        prompt: str,
        *,
        task_type: str,
        context: dict[str, Any],
        temperature: float = 0.0,
        max_tokens: int = 1200,
    ) -> tuple[OutputT, LLMResponse]:
        """Call the configured LLMProvider and stamp truthful provider metadata."""
        request = LLMRequest(
            prompt=prompt,
            system_prompt=self.system_prompt,
            task_type=task_type,
            context=context,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        try:
            model_out, llm_resp = self.provider.generate_model(
                request, self.output_model
            )
        except ProviderError as exc:
            raise AgentExecutionError(
                self.agent_name,
                f"{self.agent_name.value} provider error: {exc}",
                cause=exc,
            ) from exc

        stamped = model_out.model_copy(
            update={
                "provider": llm_resp.provider,
                "model": llm_resp.model,
                "is_simulated": llm_resp.is_simulated,
            }
        )
        return stamped, llm_resp
