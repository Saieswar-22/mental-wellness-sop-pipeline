"""SOP Retrieval Agent: retrieves only approved, published SOP passages."""

from __future__ import annotations

from typing import Optional, Protocol

from app.agents.base import BaseAgent
from app.providers.base import LLMProvider
from app.schemas.agents import RetrievedPassage, SOPRetrievalAgentOutput
from app.schemas.common import AgentExecutionStatus, AgentName
from app.schemas.pipeline import SOPRetrievalAgentInput


class SOPRetriever(Protocol):
    """Pluggable retriever interface wired to FAISS/RAG in Phase 5."""

    def retrieve(
        self,
        query: str,
        *,
        incident_category: str,
        supplied_passages: Optional[list[RetrievedPassage]] = None,
        limit: int = 5,
    ) -> tuple[list[RetrievedPassage], Optional[str]]: ...


class SuppliedPublishedSOPRetriever:
    """Phase 3 retriever adapter that filters supplied published SOP passages.

    Rejects passages lacking valid published identifiers or bearing draft/archived
    markers, and never invents SOP citations when none are supplied.
    """

    def retrieve(
        self,
        query: str,
        *,
        incident_category: str,
        supplied_passages: Optional[list[RetrievedPassage]] = None,
        limit: int = 5,
    ) -> tuple[list[RetrievedPassage], Optional[str]]:
        if not supplied_passages:
            return [], "phase3-no-rag-index"

        query_terms = {
            token.strip(".,:;!?()[]{}\"'").lower()
            for token in f"{query} {incident_category}".replace("_", " ").split()
            if len(token.strip(".,:;!?()[]{}\"'")) >= 3
        }

        eligible: list[tuple[int, RetrievedPassage]] = []
        for passage in supplied_passages:
            ref = passage.reference
            version_lower = ref.version_number.lower()
            if "draft" in version_lower or "archived" in version_lower:
                continue
            haystack = (
                f"{ref.sop_id} {ref.sop_title} {ref.section_title} {passage.content}"
            ).lower()
            overlap = sum(1 for term in query_terms if term in haystack)
            if overlap > 0 or not query_terms:
                eligible.append((overlap, passage))

        eligible.sort(key=lambda pair: pair[0], reverse=True)
        return [item[1] for item in eligible[:limit]], "phase3-supplied-published-v1"


class SOPRetrievalAgent(BaseAgent[SOPRetrievalAgentInput, SOPRetrievalAgentOutput]):
    """Retrieves approved published SOP passages and returns explicit no-result state."""

    agent_name = AgentName.SOP_RETRIEVAL
    output_model = SOPRetrievalAgentOutput
    system_prompt = (
        "You are the SOP Retrieval Agent. Only summarize published SOP passages "
        "returned by the retrieval backend. Never invent SOP IDs, page numbers, "
        "sections, or quotations. Return JSON matching SOPRetrievalAgentOutput."
    )

    def __init__(
        self,
        provider: LLMProvider,
        retriever: Optional[SOPRetriever] = None,
    ) -> None:
        super().__init__(provider)
        self._retriever = retriever or SuppliedPublishedSOPRetriever()

    def run(self, agent_input: SOPRetrievalAgentInput) -> SOPRetrievalAgentOutput:
        passages, index_version = self._retriever.retrieve(
            agent_input.query,
            incident_category=agent_input.incident_category,
            supplied_passages=agent_input.available_passages,
        )
        effective_index = agent_input.index_version or index_version
        no_match = len(passages) == 0

        context = {
            "incident_category": agent_input.incident_category,
            "flag_codes": [f.code for f in agent_input.operational_flags],
            "supplied_passages": [
                p.model_copy(update={"content": p.content[:220]}).model_dump(mode="json")
                for p in passages
            ],
            "scenario": "no_sop_match" if no_match else (agent_input.scenario_hint or ""),
        }
        output, _ = self._invoke_provider(
            agent_input.query,
            task_type="sop_retrieval",
            context=context,
        )

        # Enforce ground-truth passages from the retriever (never trust LLM-invented citations).
        references = [p.reference for p in passages]
        missing = (
            ["No approved, published SOP content matched the workflow query."]
            if no_match
            else []
        )
        warnings = (
            [
                "No published SOP passages available; response planning must mark procedural steps as ungrounded gaps."
            ]
            if no_match
            else []
        )

        return output.model_copy(
            update={
                "status": AgentExecutionStatus.COMPLETED,
                "query_used": agent_input.query,
                "passages": passages,
                "source_references": references,
                "no_relevant_source": no_match,
                "index_version": effective_index,
                "missing_information": missing,
                "warnings": warnings,
                "requires_human_review": True,
            }
        )
