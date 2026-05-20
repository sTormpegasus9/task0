from fastapi import APIRouter, Depends, HTTPException
import aiosqlite
import logging

from app.database import get_db_connection
from app.models import SummaryResponse
from app.services.declaration_service import get_declaration
from app.services.reconciliation_service import reconcile_data
from app.services.llm_service import generate_reconciliation_narrative

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/summary", tags=["Summary"])


@router.get("/{producer_id}/{month}", response_model=SummaryResponse)
async def get_summary(
    producer_id: str,
    month: str,
    db: aiosqlite.Connection = Depends(get_db_connection)
) -> SummaryResponse:
    """
    Endpoint 2: Reconciliation and Summary
    1. Fetches declaration from DB.
    2. Performs deterministic math against ERP data (NO LLM).
    3. Calls Groq LLM ONLY to write a narrative based on the math.
    """
    row = await get_declaration(db, producer_id, month)
    if not row:
        raise HTTPException(status_code=404, detail=f"No declaration found for {producer_id} in {month}.")

    declared_dict = dict(row)

    # Deterministic reconciliation — pure Python math, zero LLM
    reconciliation_result = reconcile_data(declared_dict, producer_id, month)

    # LLM narrative generation — LLM writes the story, doesn't do the analysis
    narrative = await generate_reconciliation_narrative(reconciliation_result)

    return SummaryResponse(
        reconciliation_data=reconciliation_result,
        llm_narrative=narrative
    )
