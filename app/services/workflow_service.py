"""
Workflow execution + state management + resume logic (Phase 3).

Execution modes (WORKFLOW_EXECUTION_MODE):
  inline — run inside the request (default; no Redis needed)
  queue  — enqueue ``execute_workflow_run`` on the ARQ worker
"""

from __future__ import annotations

import time
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.logging import get_logger
from app.memory.context_assembler import ContextAssembler
from app.memory.memory_manager import MemoryManager
from app.models import WorkflowRun
from app.models._base import utcnow
from app.models.workflow_run import WorkflowRunStatus
from app.observability.cost_tracker import CostTracker
from app.observability.traces import span
from app.repositories.domain import WorkflowCheckpointRepository, WorkflowRunRepository
from app.services.audit_service import AuditService
from app.tools.executor import ToolExecutor
from app.utils.hashing import to_jsonable
from app.workflows.base import DBCheckpointer, load_workflows
from app.workflows.engine import GraphExecutor, NodeRuntime, RunResult

logger = get_logger(__name__)

RESUMABLE = {
    WorkflowRunStatus.WAITING_APPROVAL.value,
    WorkflowRunStatus.WAITING_INPUT.value,
    WorkflowRunStatus.FAILED.value,
}


class WorkflowService:
    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id
        self.runs = WorkflowRunRepository(db, workspace_id)
        self.checkpoints = WorkflowCheckpointRepository(db, workspace_id)

    @staticmethod
    def definitions() -> dict:
        return load_workflows()

    def _definition(self, name: str):
        defs = load_workflows()
        if name not in defs:
            raise NotFoundError(f"Unknown workflow '{name}'")
        return defs[name]

    async def start(
        self,
        workflow_name: str,
        input_data: dict,
        user_id: UUID | None = None,
        goal_id: UUID | None = None,
        execute: bool = True,
    ) -> WorkflowRun:
        definition = self._definition(workflow_name)
        run = await self.runs.create(
            workflow_name=workflow_name,
            workflow_version=definition.version,
            status=WorkflowRunStatus.PENDING.value,
            input=to_jsonable(input_data or {}),
            state={},
            goal_id=goal_id,
            started_by=user_id,
        )
        await AuditService(self.db, self.workspace_id).record(
            "workflow.started",
            actor_type="user" if user_id else "system",
            actor_id=str(user_id) if user_id else None,
            resource_type="workflow_run",
            resource_id=str(run.id),
            payload={"workflow": workflow_name},
        )
        if not execute:
            return run
        if settings.workflow_execution_mode == "queue":
            await self._enqueue(run)
            return run
        return await self.execute(run.id)

    async def _enqueue(
        self, run: WorkflowRun
    ) -> None:  # pragma: no cover - needs redis
        from arq import create_pool
        from arq.connections import RedisSettings

        pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
        await pool.enqueue_job(
            "execute_workflow_run", str(run.id), str(self.workspace_id)
        )

    def _runtime(self, run: WorkflowRun) -> NodeRuntime:
        return NodeRuntime(
            run_id=run.id,
            workspace_id=self.workspace_id,
            user_id=run.started_by,
            db=self.db,
            services={
                "db": self.db,
                "tools": ToolExecutor(
                    self.db, self.workspace_id, workflow_run_id=run.id
                ),
                "assembler": ContextAssembler(self.db, self.workspace_id),
                "memory": MemoryManager(self.db, self.workspace_id),
                "cost": CostTracker(self.db, self.workspace_id),
            },
        )

    async def get(self, run_id: UUID) -> WorkflowRun:
        run = await self.runs.get(run_id)
        if run is None:
            raise NotFoundError("Workflow run not found")
        return run

    async def execute(self, run_id: UUID, resume=None) -> WorkflowRun:
        run = await self.get(run_id)
        graph = self._definition(run.workflow_name).graph()
        checkpointer = DBCheckpointer(self.db, self.workspace_id)
        latest = await checkpointer.latest(run.id)
        if latest is not None:
            state, start, sequence = latest.state, latest.next_node, latest.sequence
            if start is None:
                raise ConflictError("Workflow run already finished")
        else:
            state, start, sequence = {"input": run.input}, None, 0

        run.status = WorkflowRunStatus.RUNNING.value
        run.interrupt = None
        await self.db.commit()
        started = time.perf_counter()
        async with span(
            f"workflow.{run.workflow_name}", kind="workflow", run_id=str(run.id)
        ):
            result = await GraphExecutor(graph, checkpointer).run(
                run.id,
                state,
                self._runtime(run),
                start_node=start,
                resume=resume,
                sequence=sequence,
            )
        await self.db.refresh(run)
        return await self._finish(run, result, (time.perf_counter() - started) * 1000)

    async def _finish(
        self, run: WorkflowRun, result: RunResult, elapsed_ms: float
    ) -> WorkflowRun:
        status_map = {
            "completed": WorkflowRunStatus.COMPLETED,
            "failed": WorkflowRunStatus.FAILED,
            "blocked": WorkflowRunStatus.BLOCKED,
        }
        if result.status == "interrupted":
            status = (
                WorkflowRunStatus.WAITING_APPROVAL
                if result.interrupt.get("kind") == "approval"
                else WorkflowRunStatus.WAITING_INPUT
            )
        else:
            status = status_map.get(result.status, WorkflowRunStatus.FAILED)
        run.status = status.value
        run.state = result.state
        run.current_node = result.current_node
        run.next_node = result.next_node
        run.interrupt = result.interrupt
        run.error = result.error
        run.steps_executed = (run.steps_executed or 0) + result.steps
        run.duration_ms = int((run.duration_ms or 0) + elapsed_ms)
        if status in (WorkflowRunStatus.COMPLETED, WorkflowRunStatus.BLOCKED):
            run.completed_at = utcnow()
        await AuditService(self.db, self.workspace_id).record(
            f"workflow.{run.status}",
            actor_type="system",
            resource_type="workflow_run",
            resource_id=str(run.id),
            payload={"error": result.error, "interrupt": result.interrupt},
            commit=False,
        )
        await self.db.commit()
        await self.db.refresh(run)
        await self._sync_goal(run)
        logger.info(f"Workflow {run.workflow_name} {run.id} -> {run.status}")
        return run

    async def _sync_goal(self, run: WorkflowRun) -> None:
        if not run.goal_id:
            return
        from app.repositories.domain import GoalRepository

        repo = GoalRepository(self.db, self.workspace_id)
        goal = await repo.get(run.goal_id)
        if goal is None:
            return
        mapping = {"completed": "completed", "failed": "failed", "blocked": "failed"}
        new = mapping.get(run.status, "executing")
        if goal.status != new:
            await repo.update(goal, status=new)

    async def resume(self, run_id: UUID, resume_value=None) -> WorkflowRun:
        run = await self.get(run_id)
        if run.status not in RESUMABLE:
            raise ConflictError(f"Run is '{run.status}' and cannot be resumed")
        if run.status == WorkflowRunStatus.WAITING_INPUT.value and not resume_value:
            raise ValidationError(
                "This run is waiting for input — provide answers to resume"
            )
        return await self.execute(run.id, resume=resume_value)

    async def resume_for_approval(
        self, approval_id: UUID, decision: str
    ) -> WorkflowRun | None:
        """Called after a human decides an approval linked to a waiting run."""
        from app.repositories.domain import ApprovalRepository

        approval = await ApprovalRepository(self.db, self.workspace_id).get(approval_id)
        if approval is None or approval.workflow_run_id is None:
            return None
        run = await self.runs.get(approval.workflow_run_id)
        if run is None or run.status != WorkflowRunStatus.WAITING_APPROVAL.value:
            return None
        if (run.interrupt or {}).get("approval_id") != str(approval_id):
            return None
        return await self.resume(
            run.id, {"approval_id": str(approval_id), "status": decision}
        )

    async def cancel(self, run_id: UUID) -> WorkflowRun:
        run = await self.get(run_id)
        if run.status in (
            WorkflowRunStatus.COMPLETED.value,
            WorkflowRunStatus.CANCELLED.value,
        ):
            raise ConflictError(f"Run is already {run.status}")
        run.status = WorkflowRunStatus.CANCELLED.value
        run.completed_at = utcnow()
        await self.db.commit()
        return run

    async def list(
        self,
        status: str | None = None,
        workflow_name: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ):
        items = await self.runs.list(
            limit=limit, offset=offset, status=status, workflow_name=workflow_name
        )
        return items, await self.runs.count(status=status, workflow_name=workflow_name)

    async def checkpoints_for(self, run_id: UUID):
        await self.get(run_id)
        return await self.checkpoints.for_run(run_id)
