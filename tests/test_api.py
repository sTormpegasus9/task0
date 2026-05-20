import pytest
from unittest.mock import AsyncMock, patch
from httpx import AsyncClient
from app.models import SummaryResponse, AnswerResponse

# ========================
# Root and Health Tests
# ========================

@pytest.mark.asyncio
async def test_root_endpoint(client: AsyncClient):
    """Test that GET / returns API metadata correctly."""
    response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["service"] == "GreenPack EPR Service"
    assert "version" in data
    assert "endpoints" in data
    assert "submit_declaration" in data["endpoints"]


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    """Health endpoint should always return 200."""
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


# ========================
# /submit endpoint tests
# ========================

@pytest.mark.asyncio
async def test_submit_valid_declaration(client: AsyncClient):
    """Test successful declaration submission with valid data."""
    payload = {
        "producer_id": "GP-TEST-001",
        "month": "2025-01",
        "declared_quantities_kg": {
            "rigid_plastic": 1000.0,
            "flexible_plastic": 500.0,
            "multilayer_plastic": 200.0
        }
    }
    response = await client.post("/submit/", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["producer_id"] == "GP-TEST-001"
    assert data["month"] == "2025-01"
    assert "record_id" in data
    assert data["total_plastic_kg"] == 1700.0
    assert "created_at" in data


@pytest.mark.asyncio
async def test_submit_negative_kg_rejected(client: AsyncClient):
    """Negative weight values must be rejected by Pydantic validation."""
    payload = {
        "producer_id": "GP-NEG",
        "month": "2025-01",
        "declared_quantities_kg": {
            "rigid_plastic": -100,
            "flexible_plastic": 500,
            "multilayer_plastic": 200
        }
    }
    response = await client.post("/submit/", json=payload)
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_submit_invalid_month_format(client: AsyncClient):
    """Invalid month (13) must be rejected by regex validation."""
    payload = {
        "producer_id": "GP-MONTH",
        "month": "2025-13",
        "declared_quantities_kg": {
            "rigid_plastic": 100,
            "flexible_plastic": 500,
            "multilayer_plastic": 200
        }
    }
    response = await client.post("/submit/", json=payload)
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_submit_missing_required_field(client: AsyncClient):
    """Missing producer_id should fail validation."""
    payload = {
        "month": "2025-01",
        "declared_quantities_kg": {
            "rigid_plastic": 100,
            "flexible_plastic": 500,
            "multilayer_plastic": 200
        }
    }
    response = await client.post("/submit/", json=payload)
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_submit_empty_producer_id_rejected(client: AsyncClient):
    """Empty string producer_id should fail min_length=1 validation."""
    payload = {
        "producer_id": "",
        "month": "2025-01",
        "declared_quantities_kg": {
            "rigid_plastic": 100,
            "flexible_plastic": 500,
            "multilayer_plastic": 200
        }
    }
    response = await client.post("/submit/", json=payload)
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_submit_duplicate_declaration_rejected(client: AsyncClient):
    """Duplicate submission for same producer + month must return 409."""
    payload = {
        "producer_id": "GP-DUP",
        "month": "2025-06",
        "declared_quantities_kg": {
            "rigid_plastic": 500,
            "flexible_plastic": 300,
            "multilayer_plastic": 100
        }
    }
    # First submission
    response1 = await client.post("/submit/", json=payload)
    assert response1.status_code == 201

    # Duplicate submission
    response2 = await client.post("/submit/", json=payload)
    assert response2.status_code == 409


@pytest.mark.asyncio
async def test_submit_zero_kg_allowed(client: AsyncClient):
    """Zero values should be accepted (ge=0.0 allows 0)."""
    payload = {
        "producer_id": "GP-ZERO",
        "month": "2025-03",
        "declared_quantities_kg": {
            "rigid_plastic": 0.0,
            "flexible_plastic": 0.0,
            "multilayer_plastic": 0.0
        }
    }
    response = await client.post("/submit/", json=payload)
    assert response.status_code == 201
    assert response.json()["total_plastic_kg"] == 0.0


# ========================
# /summary endpoint tests
# ========================

@pytest.mark.asyncio
async def test_summary_not_found(client: AsyncClient):
    """Summary for non-existent declaration should return 404."""
    response = await client.get("/summary/NONEXISTENT/2025-01")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_summary_success_with_mock_llm(client: AsyncClient):
    """Submit a declaration and fetch summary, mocking LLM response."""
    # 1. Submit declaration
    payload = {
        "producer_id": "GP-001",
        "month": "2025-01",
        "declared_quantities_kg": {
            "rigid_plastic": 11800.0,
            "flexible_plastic": 9100.0,
            "multilayer_plastic": 3150.0
        }
    }
    await client.post("/submit/", json=payload)

    # 2. Mock Groq client and call GET /summary/GP-001/2025-01
    mock_narrative = "The summary indicates full compliance for GP-001."
    
    with patch("app.routers.summary.generate_reconciliation_narrative", new_callable=AsyncMock) as mock_gen:
        mock_gen.return_value = mock_narrative
        
        response = await client.get("/summary/GP-001/2025-01")
        assert response.status_code == 200
        data = response.json()
        
        # Verify response structure conforms to SummaryResponse
        assert data["reconciliation_data"]["producer_id"] == "GP-001"
        assert data["reconciliation_data"]["month"] == "2025-01"
        assert data["reconciliation_data"]["overall_status"] == "COMPLIANT"
        assert data["llm_narrative"] == mock_narrative
        mock_gen.assert_called_once()


# ========================
# /ask endpoint tests
# ========================

@pytest.mark.asyncio
async def test_ask_short_question_rejected(client: AsyncClient):
    """Question shorter than 5 characters should fail validation."""
    payload = {"question": "Hi"}
    response = await client.post("/ask/", json=payload)
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_ask_missing_question_rejected(client: AsyncClient):
    """Missing question field should fail validation."""
    payload = {}
    response = await client.post("/ask/", json=payload)
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_ask_success_with_mock_llm(client: AsyncClient):
    """Test successful Q&A with mock context search and LLM completion."""
    question = "What is the recycling target for rigid plastic packaging in 2024-25?"
    payload = {"question": question}

    mock_answer = "The recycling target for rigid plastic packaging in 2024-25 is 50%."
    mock_chunks = [
        {
            "text": "Producers must ensure that at least 50% of the rigid plastic packaging introduced in the market is recycled.",
            "metadata": {"source": "recycling_targets_2024.txt", "chunk_index": 1},
            "distance": 0.5
        }
    ]

    with patch("app.routers.ask.search_corpus", return_value=mock_chunks) as mock_search, \
         patch("app.routers.ask.answer_question_with_context", new_callable=AsyncMock) as mock_answer_gen:
         
        mock_answer_gen.return_value = mock_answer
        
        response = await client.post("/ask/", json=payload)
        assert response.status_code == 200
        data = response.json()
        
        assert data["question"] == question
        assert data["answer"] == mock_answer
        assert len(data["citations"]) == 1
        assert data["citations"][0]["source"] == "recycling_targets_2024.txt"
        assert data["citations"][0]["section"] == "chunk 1"
        
        mock_search.assert_called_once_with(question, n_results=3)
        mock_answer_gen.assert_called_once_with(question, mock_chunks)


@pytest.mark.asyncio
async def test_ask_no_relevant_context(client: AsyncClient):
    """When no relevant context chunks are found, it should return 'I do not know...'."""
    question = "Explain how to bake chocolate chip cookies in detail."
    payload = {"question": question}

    # Mock empty search results
    with patch("app.routers.ask.search_corpus", return_value=[]) as mock_search:
        response = await client.post("/ask/", json=payload)
        assert response.status_code == 200
        data = response.json()
        
        assert data["question"] == question
        assert data["answer"] == "I do not know based on the provided documents"
        assert len(data["citations"]) == 0
        mock_search.assert_called_once_with(question, n_results=3)
