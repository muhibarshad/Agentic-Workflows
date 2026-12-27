"""
Server-side A2A task lifecycle for AetherOS's own skills
(send -> working -> completed/failed; get; cancel). In-memory LRU store —
tasks are short-lived request/response units; durable work uses workflows.
"""

from __future__ import annotations

from collections import OrderedDict
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.a2a.schemas import (
    TERMINAL_STATES,
    Artifact,
    DataPart,
    Message,
    Task,
    TaskState,
    TaskStatus,
    TextPart,
)
from app.memory.context_assembler import ContextAssembler
from app.utils.sanitizers import detect_prompt_injection


class TaskManager:
    def __init__(self, max_tasks: int = 1000):
        self.tasks: OrderedDict[str, Task] = OrderedDict()
        self.max_tasks = max_tasks

    def _store(self, task: Task) -> Task:
        self.tasks[task.id] = task
        self.tasks.move_to_end(task.id)
        while len(self.tasks) > self.max_tasks:
            self.tasks.popitem(last=False)
        return task

    def get(self, task_id: str) -> Task | None:
        return self.tasks.get(task_id)

    def cancel(self, task_id: str) -> Task | None:
        task = self.tasks.get(task_id)
        if task and task.status.state not in TERMINAL_STATES:
            task.status = TaskStatus(state=TaskState.CANCELED)
        return task

    async def send(
        self, message: Message, db: AsyncSession, workspace_id: UUID
    ) -> Task:
        data: dict = {}
        text = ""
        for part in message.parts:
            if isinstance(part, DataPart):
                data.update(part.data)
            elif isinstance(part, TextPart):
                text += part.text + "\n"
        skill = (
            data.get("skill")
            or message.metadata.get("skill")
            or "business_goal_planning"
        )
        task = Task(
            contextId=message.contextId or message.messageId,
            status=TaskStatus(state=TaskState.WORKING),
            history=[message],
            metadata={"skill": skill},
        )
        self._store(task)

        if detect_prompt_injection(text + " " + str(data)).is_injection:
            task.status = TaskStatus(
                state=TaskState.REJECTED,
                message=Message(
                    role="agent",
                    parts=[TextPart(text="Request rejected by security policy")],
                ),
            )
            return task
        try:
            result = await self._execute(skill, data, text.strip(), db, workspace_id)
        except KeyError:
            task.status = TaskStatus(
                state=TaskState.REJECTED,
                message=Message(
                    role="agent", parts=[TextPart(text=f"Unknown skill '{skill}'")]
                ),
            )
            return task
        except Exception as exc:  # pragma: no cover - defensive
            task.status = TaskStatus(
                state=TaskState.FAILED,
                message=Message(
                    role="agent", parts=[TextPart(text=type(exc).__name__)]
                ),
            )
            return task
        task.artifacts = [Artifact(name=skill, parts=[DataPart(data=result)])]
        task.status = TaskStatus(state=TaskState.COMPLETED)
        return task

    async def _execute(
        self, skill: str, data: dict, text: str, db, workspace_id
    ) -> dict:
        from app.agents.planner_agent import PlannerAgent
        from app.agents.sales_agent import SalesAgent
        from app.agents.support_agent import SupportAgent

        context, _ = await ContextAssembler(db, workspace_id).assemble(
            query=text or data.get("message", ""), include_memory=False
        )
        if skill == "business_goal_planning":
            out = (
                await PlannerAgent().run({"goal": data.get("goal") or text}, context)
            ).output
            return {
                "intent": out.get("intent"),
                "plan": out.get("plan"),
                "needs_clarification": out.get("needs_clarification"),
            }
        if skill == "support_triage":
            ticket = {
                "customer_name": data.get("customer_name", "Customer"),
                "subject": data.get("subject", ""),
                "message": data.get("message") or text,
            }
            out = (await SupportAgent().run({"ticket": ticket}, context)).output
            return {
                k: out[k]
                for k in ("intent", "urgency", "risk_level", "route", "draft_reply")
            }
        if skill == "lead_scoring":
            out = (await SalesAgent().qualify(data.get("lead") or data, context)).output
            return {
                k: out[k]
                for k in ("score", "qualification", "breakdown", "route", "escalate")
            }
        raise KeyError(skill)


task_manager = TaskManager()
