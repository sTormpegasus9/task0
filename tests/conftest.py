import pytest
import pytest_asyncio
import os
import asyncio
from httpx import AsyncClient, ASGITransport

# Set test environment variables BEFORE importing app
# Use a file-based test DB so all connections share the same schema
os.environ["DATABASE_URL"] = "test_greenpack.db"
os.environ["GROQ_API_KEY"] = "test_key_not_real"
os.environ["CHROMA_PERSIST_DIR"] = "test_chroma_store"

from app.main import app
from app.database import init_db


@pytest.fixture(scope="session")
def event_loop():
    """Create a single event loop for the entire test session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="module")
async def client():
    """
    Async test client.
    Initializes DB schema manually since ASGITransport doesn't invoke lifespan.
    Uses file-based SQLite so all connections share the same database.
    """
    # Clean up any previous test DB
    if os.path.exists("test_greenpack.db"):
        os.remove("test_greenpack.db")

    # Initialize schema
    await init_db()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c

    # Cleanup after tests
    if os.path.exists("test_greenpack.db"):
        os.remove("test_greenpack.db")
