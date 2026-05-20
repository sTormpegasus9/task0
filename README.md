# 🌿 GreenPack EPR Service

> **AI-native FastAPI backend for Extended Producer Responsibility (EPR) compliance** — handling plastic declaration submissions, ERP reconciliation with discrepancy flagging, and RAG-based policy Q&A.

Built for GreenPack Industries, a fictional Indian plastic packaging company, to demonstrate production-grade AI integration with strict anti-hallucination safeguards.

---

## 📐 Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        FastAPI Server                          │
│                                                                 │
│  POST /submit ──► Pydantic Validation ──► SQLite (aiosqlite)   │
│       (NO LLM — pure deterministic validation)                  │
│                                                                 │
│  GET /summary/{id}/{month}                                      │
│       ├── SQLite (fetch declaration)                            │
│       ├── ERP CSV Parser (mock procurement data)                │
│       ├── Reconciliation Engine (Python math, flags >5% diff)  │
│       └── Groq LLM (narrative only — NO analysis)              │
│                                                                 │
│  POST /ask                                                      │
│       ├── SentenceTransformers (all-MiniLM-L6-v2 embeddings)   │
│       ├── ChromaDB (vector similarity search + threshold)       │
│       └── Groq LLM (answer from context ONLY, no hallucination)│
└─────────────────────────────────────────────────────────────────┘
```

### Key Architectural Decisions

| Decision | Choice | Why |
|----------|--------|-----|
| **LLM Provider** | Groq (`llama3-8b-8192`) | Fastest inference API available (sub-second), free tier, OpenAI-compatible SDK |
| **Embedding Model** | `all-MiniLM-L6-v2` | 384-dim vectors, ~80MB model, runs locally without GPU, top-5 on MTEB for its size class |
| **Vector Store** | ChromaDB (PersistentClient) | Zero-config, embedded, perfect for <100 documents. No external infra needed |
| **Database** | SQLite via `aiosqlite` | Async, zero-config, ACID-compliant. For a single-producer demo, Postgres is overkill |
| **Validation** | Pydantic v2 with `Field` constraints | Deterministic, no LLM — exactly what the task requires |

---

## 🔌 API Endpoints

### 1️⃣ `POST /submit/` — Submit Declaration

Submit monthly plastic declaration data with strict validation.

**Request:**
```json
{
  "producer_id": "GP-001",
  "month": "2025-01",
  "declared_quantities_kg": {
    "rigid_plastic": 11700,
    "flexible_plastic": 9000,
    "multilayer_plastic": 3200
  }
}
```

**Response (201):**
```json
{
  "record_id": "a1b2c3d4-...",
  "producer_id": "GP-001",
  "month": "2025-01",
  "rigid_plastic_kg": 11700.0,
  "flexible_plastic_kg": 9000.0,
  "multilayer_plastic_kg": 3200.0,
  "total_plastic_kg": 23900.0,
  "created_at": "2025-01-15T10:30:00+00:00"
}
```

**Validation rules (NO LLM):**
- `producer_id`: non-empty string
- `month`: regex `YYYY-MM` (01-12 only)
- All `_kg` fields: `>= 0.0` (no negatives)
- Duplicate `(producer_id, month)` → 409 Conflict

---

### 2️⃣ `GET /summary/{producer_id}/{month}` — Reconciliation + Summary

Compares declared plastic vs ERP procurement records. Flags discrepancies >5%.

**Response (200):**
```json
{
  "reconciliation_data": {
    "producer_id": "GP-001",
    "month": "2025-01",
    "overall_status": "DISCREPANCY_FOUND",
    "details": {
      "rigid": {
        "declared_kg": 11700.0,
        "procured_kg": 11800.0,
        "difference_kg": -100.0,
        "difference_percent": 0.85,
        "flagged": false
      },
      "flexible": { "...": "..." },
      "multilayer": { "...": "..." }
    }
  },
  "llm_narrative": "For the month of January 2025, GreenPack Industries (GP-001) declared..."
}
```

**LLM boundary:** The reconciliation math (diff calculation, 5% threshold, flagging) is 100% deterministic Python. The LLM only writes the human-readable narrative from pre-calculated data — it performs zero analysis.

---

### 3️⃣ `POST /ask/` — RAG-based Q&A

Ask questions about EPR policy. Answers sourced strictly from the document corpus with citations.

**Request:**
```json
{
  "question": "What is the recycling target for rigid plastic packaging in 2024-25?"
}
```

**Response (200):**
```json
{
  "question": "What is the recycling target for rigid plastic packaging in 2024-25?",
  "answer": "Producers must ensure that at least 50% of rigid plastic packaging (Category I) introduced in the market is recycled for FY 2024-25.",
  "citations": [
    {
      "source": "recycling_targets_2024.txt",
      "section": "chunk 1",
      "relevant_text": "Producers must ensure that at least 50% of the rigid plastic..."
    }
  ],
  "confidence_note": "Based on 3 retrieved document chunks."
}
```

**Anti-hallucination safeguards:**
- Relevance threshold filtering (distance > 1.5 = irrelevant chunks discarded)
- Temperature set to 0.0 for deterministic output
- Explicit prompt constraint: "If the answer cannot be found → respond with 'I do not know based on the provided documents'"

---

## 📁 Project Structure

```
greenpack-epr-service/
├── app/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app with lifespan events
│   ├── config.py                # Pydantic settings from .env
│   ├── database.py              # SQLite schema + connection manager
│   ├── models.py                # All Pydantic request/response models
│   ├── routers/
│   │   ├── submit.py            # POST /submit
│   │   ├── summary.py           # GET /summary/{id}/{month}
│   │   └── ask.py               # POST /ask
│   ├── services/
│   │   ├── declaration_service.py   # CRUD for declarations
│   │   ├── reconciliation_service.py # Deterministic diff engine
│   │   ├── llm_service.py           # Groq LLM integration
│   │   └── rag_service.py           # ChromaDB + embeddings
│   └── utils/
│       └── erp_parser.py        # CSV parser for mock ERP data
├── data/
│   ├── erp_records.csv          # Mock ERP procurement records
│   └── rag_corpus/              # 5 EPR policy documents
│       ├── cpcb_epr_guidelines.txt
│       ├── epr_compliance_faq.txt
│       ├── plastic_waste_management_rules.txt
│       ├── producer_responsibility_framework.txt
│       └── recycling_targets_2024.txt
├── tests/
│   ├── conftest.py              # Async fixtures + test env
│   ├── test_api.py              # Endpoint integration tests (12 tests)
│   └── test_services.py         # Service unit tests (9 tests)
├── .env.example                 # Template for environment variables
├── .gitignore                   # Excludes .env, __pycache__, *.db, chroma_store/
├── requirements.txt             # Pinned dependencies
└── README.md
```

---

## 🚀 Setup Instructions

### 1. Create Virtual Environment
```bash
python -m venv venv
source venv/bin/activate        # Linux/Mac
venv\Scripts\activate           # Windows
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure Environment
```bash
cp .env.example .env
# Edit .env and add your Groq API Key
```

### 4. Run Server
```bash
uvicorn app.main:app --reload
```

### 5. Run Tests
```bash
pytest tests/ -v
```

---

## 🧪 Sample curl Commands

```bash
# 1. Submit a declaration
curl -X POST http://127.0.0.1:8000/submit/ \
  -H "Content-Type: application/json" \
  -d '{"producer_id":"GP-001","month":"2025-01","declared_quantities_kg":{"rigid_plastic":11700,"flexible_plastic":9000,"multilayer_plastic":3200}}'

# 2. Get reconciliation summary
curl http://127.0.0.1:8000/summary/GP-001/2025-01

# 3. Ask a policy question (RAG)
curl -X POST http://127.0.0.1:8000/ask/ \
  -H "Content-Type: application/json" \
  -d '{"question":"What is the recycling target for rigid plastic packaging in 2024-25?"}'

# 4. Health check
curl http://127.0.0.1:8000/health
```

---

## 🧠 AI/LLM Usage Philosophy

### Where LLM IS used:
- **`/summary`**: Narrative generation ONLY — the LLM receives pre-calculated reconciliation data and writes a human-readable summary. It performs zero math.
- **`/ask`**: Answer generation from retrieved context — strict prompt constraints prevent hallucination.

### Where LLM is NOT used (intentionally):
- **`/submit`**: Pure Pydantic validation. No ambiguity, no NLP needed. Using an LLM here would be over-engineering and introduce non-determinism.
- **Reconciliation math**: Percentage calculations, 5% threshold comparison, flagging — all deterministic Python. An LLM would be unreliable for precise arithmetic.
- **ERP CSV parsing**: Structured data → `csv.DictReader`. LLMs are not parsers.

### AI Assistant Usage
This project was built using the **Antigravity AI coding agent** with the **ZHTDA (Zero-Hallucination Test-Driven Architect)** protocol enforced. The AI agent was used for:
- Architecture design and file structure planning
- Writing production code with strict type hints
- Generating comprehensive test suites
- Authoring RAG corpus documents
- Debugging and integration testing

---

## 🔄 What I Would Do Differently Next Time

1. **Repository Pattern**: Abstract database operations behind an interface (`DeclarationRepository`) so switching from SQLite to Postgres requires zero service-layer changes.
2. **Semantic Chunking**: Use `langchain.text_splitter.RecursiveCharacterTextSplitter` with token-aware splitting instead of naive paragraph chunking — especially important for larger document corpora.
3. **Response Caching**: Cache LLM narrative responses for identical reconciliation inputs using Redis or `lru_cache` to reduce API costs and latency.
4. **Structured LLM Output**: Use Groq's JSON mode or Pydantic-constrained output parsing to guarantee the LLM response matches a schema, eliminating any remaining hallucination vectors.
