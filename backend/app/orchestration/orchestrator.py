"""Pipeline orchestrator coordinating the 5 agents, retries, persistence, and gates."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable, Optional, TypeVar
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.agents.audit_agent import AuditAgent
from app.agents.base import AgentExecutionError
from app.agents.intake_agent import IntakeAgent
from app.agents.response_planning_agent import ResponsePlanningAgent
from app.agents.rubric import (
    evaluate_deterministic_concern_assessment,
    evaluate_operational_rubric,
)
from app.agents.sop_retrieval_agent import SOPRetrievalAgent, SOPRetriever
from app.agents.triage_agent import TriageAgent
from app.core.logging import get_logger
from app.core.permissions import RoleName
from app.db.models.agent_execution import AgentExecution, AgentOutput, WorkflowRun
from app.providers.base import (
    LLMProvider,
    ProviderRateLimitError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.schemas.agents import (
    AgentOutputEnvelope,
    AuditAgentOutput,
    ConcernAssessment,
    IntakeAgentOutput,
    OperationalFlag,
    ResponsePlanningAgentOutput,
    RetrievedPassage,
    SOPRetrievalAgentOutput,
    TriageAgentOutput,
)
from app.schemas.common import AgentExecutionStatus, AgentName
from app.schemas.incident import IncidentCreate
from app.schemas.pipeline import (
    AgentExecutionSummary,
    AuditAgentInput,
    IntakeAgentInput,
    PipelineRunResult,
    ResponsePlanningAgentInput,
    SOPRetrievalAgentInput,
    TriageAgentInput,
)
from app.schemas.workflow import IncidentStatus, validate_incident_transition
from app.services.audit_service import record_audit_event

logger = get_logger(__name__)

OutputModelT = TypeVar("OutputModelT", bound=AgentOutputEnvelope)

TRANSIENT_PROVIDER_ERRORS = (
    ProviderTimeoutError,
    ProviderRateLimitError,
    ProviderUnavailableError,
)


class HumanReviewGateError(PermissionError):
    """Raised when a workflow attempts to bypass mandatory human review."""


def utcnow() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


class PipelineOrchestrator:
    """Executes Intake -> Triage -> SOP Retrieval -> Response Planning -> Audit."""

    def __init__(
        self,
        provider: LLMProvider,
        *,
        sop_retriever: Optional[SOPRetriever] = None,
        db: Optional[Session] = None,
        max_retries: int = 1,
    ) -> None:
        self.provider = provider
        self.db = db
        self.max_retries = max(0, max_retries)
        self.intake_agent = IntakeAgent(provider)
        self.triage_agent = TriageAgent(provider)
        self.retrieval_agent = SOPRetrievalAgent(provider, retriever=sop_retriever)
        self.planning_agent = ResponsePlanningAgent(provider)
        self.audit_agent = AuditAgent(provider)

    @staticmethod
    def assert_human_review_gate(
        target_status: IncidentStatus,
        *,
        human_review_approved: bool,
    ) -> None:
        """Prevent bypassing the mandatory human review gate."""
        if target_status in (
            IncidentStatus.APPROVED_BY_REVIEWER,
            IncidentStatus.FINALIZED,
        ) and not human_review_approved:
            raise HumanReviewGateError(
                f"Cannot transition to '{target_status.value}' without authorized human reviewer approval."
            )

    def run_pipeline(
        self,
        incident: IncidentCreate,
        *,
        incident_ref: Optional[str] = None,
        incident_id: Optional[UUID] = None,
        actor_id: Optional[UUID] = None,
        actor_role: Optional[RoleName] = None,
        available_passages: Optional[list[RetrievedPassage]] = None,
        published_sop_ids: Optional[set[str]] = None,
        pause_on_needs_info: bool = False,
        scenario_hint: Optional[str] = None,
        trace_id: Optional[str] = None,
    ) -> PipelineRunResult:
        """Run the 5-agent procedural pipeline and persist execution records."""
        resolved_trace = trace_id or f"trace-{uuid4().hex[:16]}"
        resolved_ref = incident_ref or incident.synthetic_subject_alias
        status = validate_incident_transition(
            IncidentStatus.SUBMITTED, IncidentStatus.PROCESSING
        )
        workflow_run = self._create_workflow_run(
            trace_id=resolved_trace,
            incident_ref=resolved_ref,
            incident_id=incident_id,
            actor_id=actor_id,
            status=status,
            incident=incident,
        )

        executions: list[AgentExecutionSummary] = []
        intake_out: Optional[IntakeAgentOutput] = None
        triage_out: Optional[TriageAgentOutput] = None
        retrieval_out: Optional[SOPRetrievalAgentOutput] = None
        planning_out: Optional[ResponsePlanningAgentOutput] = None
        audit_out: Optional[AuditAgentOutput] = None

        try:
            # 1. Intake: extract normalized facts, gaps, contradictions, and escalation indicators.
            intake_out = self._run_stage_with_retry(
                workflow_run=workflow_run,
                trace_id=resolved_trace,
                agent_name=AgentName.INTAKE,
                step_order=1,
                executions=executions,
                fn=lambda: self.intake_agent.run(
                    IntakeAgentInput(incident=incident, scenario_hint=scenario_hint)
                ),
            )

            # 2. Deterministic operational rules + SOP Retrieval (Sentence Transformers + FAISS).
            pre_flags, _ = evaluate_operational_rubric(incident, intake_out)
            pre_assessment = evaluate_deterministic_concern_assessment(
                incident, intake_out
            )
            retrieval_query = self._build_retrieval_query(
                incident,
                operational_flags=pre_flags,
                concern_assessment=pre_assessment,
            )
            retrieval_out = self._run_stage_with_retry(
                workflow_run=workflow_run,
                trace_id=resolved_trace,
                agent_name=AgentName.SOP_RETRIEVAL,
                step_order=2,
                executions=executions,
                fn=lambda: self.retrieval_agent.run(
                    SOPRetrievalAgentInput(
                        query=retrieval_query,
                        incident_category=incident.incident_category,
                        operational_flags=pre_flags,
                        available_passages=list(available_passages or []),
                        scenario_hint=scenario_hint,
                    )
                ),
            )

            # 3. Triage & Concern Assessment: send narrative + indicators + retrieved SOPs to LLM,
            #    then validate schema, enforce escalation rules, and verify SOP citations.
            triage_out = self._run_stage_with_retry(
                workflow_run=workflow_run,
                trace_id=resolved_trace,
                agent_name=AgentName.TRIAGE,
                step_order=3,
                executions=executions,
                fn=lambda: self.triage_agent.run(
                    TriageAgentInput(
                        incident=incident,
                        intake_output=intake_out,
                        retrieved_passages=list(retrieval_out.passages),
                        scenario_hint=scenario_hint,
                    )
                ),
            )

            # 4. Response Planning (always requires human review)
            planning_out = self._run_stage_with_retry(
                workflow_run=workflow_run,
                trace_id=resolved_trace,
                agent_name=AgentName.RESPONSE_PLANNING,
                step_order=4,
                executions=executions,
                fn=lambda: self.planning_agent.run(
                    ResponsePlanningAgentInput(
                        incident=incident,
                        intake_output=intake_out,
                        triage_output=triage_out,
                        retrieval_output=retrieval_out,
                        scenario_hint=scenario_hint,
                    )
                ),
            )

            # Ensure LEVEL 1 immediate human attention is never blocked by needs_information pause.
            is_level_1_escalation = bool(
                triage_out.concern_assessment is not None
                and triage_out.concern_assessment.urgency_level
                == "level_1_immediate_human_attention"
            )
            target_status = (
                IncidentStatus.NEEDS_INFORMATION
                if pause_on_needs_info
                and intake_out.status == AgentExecutionStatus.NEEDS_INPUT
                and not is_level_1_escalation
                else IncidentStatus.AWAITING_HUMAN_REVIEW
            )
            self.assert_human_review_gate(target_status, human_review_approved=False)
            status = validate_incident_transition(status, target_status)

            # 5. Audit
            audit_out = self._run_stage_with_retry(
                workflow_run=workflow_run,
                trace_id=resolved_trace,
                agent_name=AgentName.AUDIT,
                step_order=5,
                executions=executions,
                fn=lambda: self.audit_agent.run(
                    AuditAgentInput(
                        workflow_status=status,
                        intake_output=intake_out,
                        triage_output=triage_out,
                        retrieval_output=retrieval_out,
                        planning_output=planning_out,
                        human_review_approved=False,
                        published_sop_ids=published_sop_ids,
                        scenario_hint=scenario_hint,
                    )
                ),
            )

            self._complete_workflow_run(
                workflow_run,
                status=status,
                error_message=None,
                actor_id=actor_id,
                actor_role=actor_role,
                trace_id=resolved_trace,
            )

            return PipelineRunResult(
                workflow_run_id=workflow_run.id if workflow_run else None,
                trace_id=resolved_trace,
                incident_ref=resolved_ref,
                final_status=status,
                provider=self.provider.provider_mode,
                model=self.provider.model_name,
                is_simulated=self.provider.is_simulated,
                executions=executions,
                intake_output=intake_out,
                triage_output=triage_out,
                retrieval_output=retrieval_out,
                response_planning_output=planning_out,
                audit_output=audit_out,
                metadata={
                    "human_review_required": True,
                    "rubric_version": triage_out.rubric_version,
                },
            )

        except Exception as exc:
            status = validate_incident_transition(
                IncidentStatus.PROCESSING, IncidentStatus.PROCESSING_FAILED
            )
            error_msg = f"{type(exc).__name__}: {exc}"
            self._complete_workflow_run(
                workflow_run,
                status=status,
                error_message=error_msg,
                actor_id=actor_id,
                actor_role=actor_role,
                trace_id=resolved_trace,
            )
            logger.error(
                "Workflow pipeline failed",
                extra={
                    "extra_data": {
                        "trace_id": resolved_trace,
                        "provider": self.provider.provider_mode.value,
                        "model": self.provider.model_name,
                        "error_type": type(exc).__name__,
                    }
                },
            )
            return PipelineRunResult(
                workflow_run_id=workflow_run.id if workflow_run else None,
                trace_id=resolved_trace,
                incident_ref=resolved_ref,
                final_status=status,
                provider=self.provider.provider_mode,
                model=self.provider.model_name,
                is_simulated=self.provider.is_simulated,
                executions=executions,
                intake_output=intake_out,
                triage_output=triage_out,
                retrieval_output=retrieval_out,
                response_planning_output=planning_out,
                audit_output=audit_out,
                error_message=error_msg,
            )

    def _run_stage_with_retry(
        self,
        *,
        workflow_run: Optional[WorkflowRun],
        trace_id: str,
        agent_name: AgentName,
        step_order: int,
        executions: list[AgentExecutionSummary],
        fn: Callable[[], OutputModelT],
    ) -> OutputModelT:
        attempts = self.max_retries + 1
        last_exc: Exception | None = None

        for attempt in range(1, attempts + 1):
            started_at = utcnow()
            exec_row = self._start_execution(
                workflow_run=workflow_run,
                trace_id=trace_id,
                agent_name=agent_name,
                step_order=step_order,
                attempt_number=attempt,
                started_at=started_at,
            )
            try:
                result = fn()
                completed_at = utcnow()
                self._finish_execution_success(
                    exec_row=exec_row,
                    result=result,
                    completed_at=completed_at,
                )
                executions.append(
                    AgentExecutionSummary(
                        id=exec_row.id if exec_row else None,
                        workflow_run_id=workflow_run.id if workflow_run else None,
                        trace_id=trace_id,
                        agent_name=agent_name,
                        step_order=step_order,
                        attempt_number=attempt,
                        status=result.status,
                        provider=result.provider,
                        model=result.model,
                        is_simulated=result.is_simulated,
                        started_at=started_at,
                        completed_at=completed_at,
                    )
                )
                logger.info(
                    "Agent stage completed",
                    extra={
                        "extra_data": {
                            "trace_id": trace_id,
                            "agent_name": agent_name.value,
                            "step_order": step_order,
                            "attempt_number": attempt,
                            "status": result.status.value,
                            "provider": result.provider.value,
                            "model": result.model,
                        }
                    },
                )
                return result
            except Exception as exc:
                completed_at = utcnow()
                last_exc = exc
                self._finish_execution_failure(
                    exec_row=exec_row,
                    exc=exc,
                    completed_at=completed_at,
                )
                executions.append(
                    AgentExecutionSummary(
                        id=exec_row.id if exec_row else None,
                        workflow_run_id=workflow_run.id if workflow_run else None,
                        trace_id=trace_id,
                        agent_name=agent_name,
                        step_order=step_order,
                        attempt_number=attempt,
                        status=AgentExecutionStatus.FAILED,
                        provider=self.provider.provider_mode,
                        model=self.provider.model_name,
                        is_simulated=self.provider.is_simulated,
                        error_type=type(exc).__name__,
                        error_message=str(exc),
                        started_at=started_at,
                        completed_at=completed_at,
                    )
                )
                is_transient = isinstance(exc, TRANSIENT_PROVIDER_ERRORS) or (
                    isinstance(exc, AgentExecutionError)
                    and isinstance(exc.cause, TRANSIENT_PROVIDER_ERRORS)
                )
                if not is_transient or attempt >= attempts:
                    raise

        assert last_exc is not None
        raise last_exc

    @staticmethod
    def _build_retrieval_query(
        incident: IncidentCreate,
        triage_output: Optional[TriageAgentOutput] = None,
        *,
        operational_flags: Optional[list[OperationalFlag]] = None,
        concern_assessment: Optional[ConcernAssessment] = None,
    ) -> str:
        flags = (
            operational_flags
            if operational_flags is not None
            else (triage_output.operational_flags if triage_output is not None else [])
        )
        assessment = concern_assessment or (
            triage_output.concern_assessment if triage_output is not None else None
        )
        flag_labels = " ".join(flag.label for flag in flags)
        support = incident.support_requested or ""
        narrative = (incident.narrative_summary or "").strip()[:360]
        extra = (incident.additional_context or "").strip()[:200]
        assessment_cues = ""
        if assessment is not None:
            cue_parts = [assessment.urgency_label]
            if assessment.information_gaps or assessment.contradictions:
                cue_parts.append("missing information contradiction clarification exception handling")
            if assessment.escalation_required:
                cue_parts.append("immediate coordinator escalation crisis response")
            assessment_cues = " ".join(cue_parts)
        parts = [
            incident.incident_category,
            incident.title,
            support,
            narrative,
            extra,
            flag_labels,
            assessment_cues,
        ]
        return " ".join(p for p in parts if p).strip()

    def _create_workflow_run(
        self,
        *,
        trace_id: str,
        incident_ref: str,
        incident_id: Optional[UUID],
        actor_id: Optional[UUID],
        status: IncidentStatus,
        incident: IncidentCreate,
    ) -> Optional[WorkflowRun]:
        if self.db is None:
            return None
        row = WorkflowRun(
            trace_id=trace_id,
            incident_ref=incident_ref,
            incident_id=incident_id,
            initiated_by_id=actor_id,
            status=status.value,
            provider=self.provider.provider_mode.value,
            model=self.provider.model_name,
            is_simulated=self.provider.is_simulated,
            input_payload={
                "incident_category": incident.incident_category,
                "synthetic_subject_alias": incident.synthetic_subject_alias,
                "is_synthetic": incident.is_synthetic,
            },
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def _start_execution(
        self,
        *,
        workflow_run: Optional[WorkflowRun],
        trace_id: str,
        agent_name: AgentName,
        step_order: int,
        attempt_number: int,
        started_at: datetime,
    ) -> Optional[AgentExecution]:
        if self.db is None or workflow_run is None:
            return None
        row = AgentExecution(
            workflow_run_id=workflow_run.id,
            trace_id=trace_id,
            agent_name=agent_name.value,
            step_order=step_order,
            attempt_number=attempt_number,
            status=AgentExecutionStatus.RUNNING.value,
            provider=self.provider.provider_mode.value,
            model=self.provider.model_name,
            is_simulated=self.provider.is_simulated,
            started_at=started_at,
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def _finish_execution_success(
        self,
        *,
        exec_row: Optional[AgentExecution],
        result: AgentOutputEnvelope,
        completed_at: datetime,
    ) -> None:
        if self.db is None or exec_row is None:
            return
        exec_row.status = result.status.value
        exec_row.provider = result.provider.value
        exec_row.model = result.model
        exec_row.is_simulated = result.is_simulated
        exec_row.completed_at = completed_at

        output_row = AgentOutput(
            agent_execution_id=exec_row.id,
            agent_name=result.agent_name.value,
            summary=result.summary,
            requires_human_review=result.requires_human_review,
            output_json=result.model_dump(mode="json"),
        )
        self.db.add(output_row)
        self.db.commit()

    def _finish_execution_failure(
        self,
        *,
        exec_row: Optional[AgentExecution],
        exc: Exception,
        completed_at: datetime,
    ) -> None:
        if self.db is None or exec_row is None:
            return
        exec_row.status = AgentExecutionStatus.FAILED.value
        exec_row.error_type = type(exc).__name__
        exec_row.error_message = str(exc)
        exec_row.completed_at = completed_at
        self.db.commit()

    def _complete_workflow_run(
        self,
        workflow_run: Optional[WorkflowRun],
        *,
        status: IncidentStatus,
        error_message: Optional[str],
        actor_id: Optional[UUID],
        actor_role: Optional[RoleName],
        trace_id: str,
    ) -> None:
        if self.db is None or workflow_run is None:
            return
        workflow_run.status = status.value
        workflow_run.error_message = error_message
        workflow_run.completed_at = utcnow()
        record_audit_event(
            self.db,
            actor_id=actor_id,
            actor_role=actor_role,
            action=(
                "workflow.failed"
                if status == IncidentStatus.PROCESSING_FAILED
                else "workflow.completed"
            ),
            entity_type="workflow_run",
            entity_id=str(workflow_run.id),
            summary=f"Pipeline finished with status '{status.value}'.",
            after_state={"status": status.value},
            trace_id=trace_id,
            provider=self.provider.provider_mode,
            model=self.provider.model_name,
            commit=False,
        )
        self.db.commit()
