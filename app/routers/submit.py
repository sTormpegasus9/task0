from fastapi import APIRouter, Depends, HTTPException
import aiosqlite
import logging
from app.models import DeclarationRequest, DeclarationResponse
from app.database import get_db_connection
from app.services.declaration_service import create_declaration

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/submit", tags=["Submit"])

@router.post("/", response_model=DeclarationResponse, status_code=201)
async def submit_declaration(
    request: DeclarationRequest,
    db: aiosqlite.Connection = Depends(get_db_connection)
):
    """
    Submit a monthly plastic declaration.
    Validates input using Pydantic (No LLM).
    Returns the stored declaration.
    """
    try:
        response = await create_declaration(db, request)
        return response
    except ValueError as ve:
        raise HTTPException(status_code=409, detail=str(ve))
    except Exception as e:
        logger.error(f"Unexpected error in submit_declaration: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
