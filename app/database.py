import aiosqlite
import logging
from app.config import get_settings

logger = logging.getLogger(__name__)

async def get_db_connection():
    """Context manager-like behavior for FastAPI dependencies, yielding an aiosqlite connection."""
    settings = get_settings()
    conn = await aiosqlite.connect(settings.DATABASE_URL)
    conn.row_factory = aiosqlite.Row
    try:
        yield conn
    finally:
        await conn.close()

async def init_db():
    """Initializes the database schema."""
    settings = get_settings()
    logger.info(f"Initializing database at {settings.DATABASE_URL}")
    async with aiosqlite.connect(settings.DATABASE_URL) as db:
        await db.execute('''
            CREATE TABLE IF NOT EXISTS declarations (
                id TEXT PRIMARY KEY,
                producer_id TEXT NOT NULL,
                month TEXT NOT NULL,
                rigid_kg REAL NOT NULL,
                flexible_kg REAL NOT NULL,
                multilayer_kg REAL NOT NULL,

                total_kg REAL NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(producer_id, month)
            )
        ''')
        await db.commit()
    logger.info("Database schema initialized successfully.")
