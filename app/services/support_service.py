"""Support ticket routing + resolution (Phase 5/9)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.support_agent import SupportAgent
from app.core.exceptions import NotFoundError, ValidationError
from app.memory.context_assembler import ContextAssembler
from app.models import SupportTicket
from app.models.conversation import TicketStatus
from app.repositories.domain import SupportTicketRepository
from app.schemas.support import TicketCreate
from app.services.knowledge_service import KnowledgeService
from app.services.workflow_service import WorkflowService
from app.tools.executor import ToolExecutor
from app.utils.sanitizers import detect_prompt_injection


class SupportService:
    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id
        self.repo = SupportTicketRepository(db, workspace_id)

    async def get(self, ticket_id: UUID) -> SupportTicket:
        t = await self.repo.get(ticket_id)
        if t is None:
            raise NotFoundError("Ticket not found")
        return t

    async def create(self, data: TicketCreate, user_id: UUID | None):
        ticket = await self.repo.create(
            **data.model_dump(exclude={"auto_process"}),
            injection_flagged=detect_prompt_injection(
                f"{data.subject} {data.message}"
            ).is_injection,
        )
        run = None
        if data.auto_process:
            run = await self.process(ticket.id, user_id)
            await self.db.refresh(ticket)
        return ticket, run

    async def process(self, ticket_id: UUID, user_id: UUID | None):
        await self.get(ticket_id)
        return await WorkflowService(self.db, self.workspace_id).start(
            "support_resolution", {"ticket_id": str(ticket_id)}, user_id=user_id
        )

    async def classify(self, ticket_id: UUID) -> dict:
        t = await self.get(ticket_id)
        context, _ = await ContextAssembler(self.db, self.workspace_id).assemble(
            include_memory=False
        )
        hits = await KnowledgeService(self.db, self.workspace_id).search(
            f"{t.subject} {t.message}", 3
        )
        result = await SupportAgent().run(
            {
                "ticket": {
                    "customer_name": t.customer_name,
                    "subject": t.subject,
                    "message": t.message,
                },
                "knowledge": [h.model_dump(mode="json") for h in hits],
            },
            context,
        )
        o = result.output
        return {
            k: o[k]
            for k in (
                "intent",
                "intent_confidence",
                "urgency",
                "risk_level",
                "route",
                "draft_reply",
                "knowledge_refs",
                "injection_flagged",
            )
        }

    async def reply(self, ticket_id: UUID, reply: str, send: bool):
        t = await self.get(ticket_id)
        executor = ToolExecutor(self.db, self.workspace_id)
        await executor.call(
            "user", "draft_customer_reply", {"ticket_id": str(t.id), "reply": reply}
        )
        outcome = None
        if send:
            if not t.customer_email:
                raise ValidationError("Ticket has no customer email")
            outcome = await executor.call(
                "user",
                "send_email",
                {
                    "to": t.customer_email,
                    "subject": f"Re: {t.subject}"[:255],
                    "body": reply,
                    "related_type": "ticket",
                    "related_id": str(t.id),
                },
            )
            if outcome.ok:
                t.status = TicketStatus.RESOLVED.value
                t.final_reply = reply
                t.resolution_route = t.resolution_route or "human"
                await self.db.commit()
        await self.db.refresh(t)
        return t, outcome

    async def close(self, ticket_id: UUID) -> SupportTicket:
        return await self.repo.update(
            await self.get(ticket_id), status=TicketStatus.CLOSED.value
        )

    async def list(self, status=None, intent=None, limit=50, offset=0):
        items = await self.repo.list(
            limit=limit, offset=offset, status=status, intent=intent
        )
        return items, await self.repo.count(status=status, intent=intent)
