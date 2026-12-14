"""Agent execution & synthetic pipeline preview routes (/api/agents)."""

from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.dependencies.auth import require_permissions
from app.core.config import Settings, get_settings
from app.core.permissions import Permission, RoleName
from app.db.models.agent_execution import AgentExecution, WorkflowRun
from app.db.models.user import User
from app.db.session import get_db
from app.orchestration.orchestrator import PipelineOrchestrator
from app.providers.base import ProviderConfigurationError
from app.providers.factory import get_llm_provider
from app.rag.retrieval import FAISSSOPRetriever
from app.schemas.common import AgentExecutionStatus, AgentName, ProviderMode
from app.schemas.incident import IncidentCreate
from app.schemas.pipeline import AgentExecutionSummary, PipelineRunResult
from app.schemas.workflow import IncidentStatus

router = APIRouter(prefix="/api/agents", tags=["agents"])


@router.post("/run-synthetic", response_model=PipelineRunResult)
def run_synthetic_pipeline(
    payload: IncidentCreate,
    current_user: User = Depends(require_permissions(Permission.INCIDENT_RUN_WORKFLOW)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PipelineRunResult:
    """Execute the 5-agent pipeline on a synthetic incident using configured provider."""
    if not payload.is_synthetic:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only synthetic records (is_synthetic=True) may use /api/agents/run-synthetic.",
        )

    try:
        provider = get_llm_provider(settings, db=db)
    except ProviderConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    trace_id = f"trace-{uuid4().hex[:16]}"
    retriever = FAISSSOPRetriever(db=db, settings=settings, trace_id=trace_id)
    orchestrator = PipelineOrchestrator(
        provider=provider,
        sop_retriever=retriever,
        db=db,
    )
    return orchestrator.run_pipeline(
        payload,
        actor_id=current_user.id,
        actor_role=RoleName(current_user.role),
        trace_id=trace_id,
    )


@router.get("/workflows/{trace_id}")
def get_workflow_executions(
    trace_id: str,
    _: User = Depends(require_permissions(Permission.INCIDENT_READ)),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return persisted WorkflowRun, AgentExecution, and AgentOutput records."""
    stmt = (
        select(WorkflowRun)
        .where(WorkflowRun.trace_id == trace_id)
        .options(selectinload(WorkflowRun.executions).selectinload(AgentExecution.output))
    )
    run = db.scalar(stmt)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow trace not found.",
        )

    executions = [
        AgentExecutionSummary(
            id=ex.id,
            workflow_run_id=ex.workflow_run_id,
            trace_id=ex.trace_id,
            agent_name=AgentName(ex.agent_name),
            step_order=ex.step_order,
            attempt_number=ex.attempt_number,
            status=AgentExecutionStatus(ex.status),
            provider=ProviderMode(ex.provider),
            model=ex.model,
            is_simulated=ex.is_simulated,
            error_type=ex.error_type,
            error_message=ex.error_message,
            started_at=ex.started_at,
            completed_at=ex.completed_at,
        )
        for ex in run.executions
    ]
    outputs = [
        ex.output.output_json
        for ex in run.executions
        if ex.output is not None
    ]

    return {
        "workflow_run_id": str(run.id),
        "trace_id": run.trace_id,
        "incident_ref": run.incident_ref,
        "status": IncidentStatus(run.status).value,
        "provider": run.provider,
        "model": run.model,
        "is_simulated": run.is_simulated,
        "started_at": run.started_at.isoformat(),
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "executions": [e.model_dump(mode="json") for e in executions],
        "outputs": outputs,
    }
