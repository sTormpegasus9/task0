import uuid
import logging
from datetime import datetime, timezone
import aiosqlite
from app.models import DeclarationRequest, DeclarationResponse

logger = logging.getLogger(__name__)

async def create_declaration(db: aiosqlite.Connection, data: DeclarationRequest) -> DeclarationResponse:
    """
    Creates a new declaration record in the database.
    Raises ValueError if a record for the same producer and month already exists.
    """
    record_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    total_kg = data.declared_quantities_kg.rigid_plastic + data.declared_quantities_kg.flexible_plastic + data.declared_quantities_kg.multilayer_plastic

    query = '''
        INSERT INTO declarations (
            id, producer_id, month, rigid_kg, flexible_kg, multilayer_kg, total_kg, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    '''
    
    try:
        await db.execute(query, (
            record_id,
            data.producer_id,
            data.month,
            data.declared_quantities_kg.rigid_plastic,
            data.declared_quantities_kg.flexible_plastic,
            data.declared_quantities_kg.multilayer_plastic,
            total_kg,
            created_at
        ))
        await db.commit()
        logger.info(f"Created declaration {record_id} for producer {data.producer_id} ({data.month})")
    except aiosqlite.IntegrityError as e:
        logger.warning(f"Integrity error creating declaration: {e}")
        raise ValueError(f"Declaration for producer {data.producer_id} and month {data.month} already exists.")

    return DeclarationResponse(
        record_id=record_id,
        producer_id=data.producer_id,
        month=data.month,
        declared_quantities_kg={
            "rigid_plastic": data.declared_quantities_kg.rigid_plastic,
            "flexible_plastic": data.declared_quantities_kg.flexible_plastic,
            "multilayer_plastic": data.declared_quantities_kg.multilayer_plastic
        },
        total_plastic_kg=total_kg,
        created_at=created_at
    )

async def get_declaration(db: aiosqlite.Connection, producer_id: str, month: str) -> aiosqlite.Row | None:
    """
    Fetches a declaration for a specific producer and month.
    """
    query = '''
        SELECT * FROM declarations 
        WHERE producer_id = ? AND month = ?
    '''
    cursor = await db.execute(query, (producer_id, month))
    row = await cursor.fetchone()
    return row
