from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from app.models.chunk import Chunk


@dataclass
class RetrievalFilters:
    """
    Retrieval query pe lagne wale metadata filters.

    website_id hamesha REQUIRED hai — yeh multi-tenant isolation ki
    hard boundary hai. Kisi bhi surat mein iske bina query allowed
    nahi honi chahiye, warna Website A ka data Website B ke chat
    mein leak ho sakta hai.

    page_ids optional hai — future mein agar user apna sawaal ek
    specific page/section tak limit karna chahe.
    """

    website_id: UUID
    page_ids: list[UUID] = field(default_factory=list)


def apply_filters(stmt, filters: RetrievalFilters):
    """
    SQLAlchemy select statement pe filters apply karta hai.
    PgVectorStore isay use karega — taake filter logic ek hi jagah
    maintain ho (kal koi naya filter, jaise 'crawled_after' date,
    add karna ho to sirf yahan add hoga, pgvector_store.py ko
    chhuna nahi paregа).
    """
    stmt = stmt.where(Chunk.website_id == filters.website_id)

    if filters.page_ids:
        stmt = stmt.where(Chunk.page_id.in_(filters.page_ids))

    return stmt
