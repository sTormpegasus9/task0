from fastapi import APIRouter, HTTPException
import logging
from app.models import QuestionRequest, AnswerResponse, Citation
from app.services.rag_service import search_corpus
from app.services.llm_service import answer_question_with_context

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ask", tags=["Ask"])

@router.post("/", response_model=AnswerResponse)
async def ask_question(request: QuestionRequest):
    """
    Endpoint 3: RAG-based Q&A
    Retrieves context from mock policy docs via ChromaDB.
    Asks Groq LLM to generate an answer without hallucination.
    """
    question = request.question
    
    # 1. Retrieve top 3 relevant chunks
    chunks = search_corpus(question, n_results=3)
    
    if not chunks:
        return AnswerResponse(
            question=question,
            answer="I do not know based on the provided documents",
            citations=[],
            confidence_note="No relevant documents found."
        )
        
    # 2. Generate answer with LLM
    answer = await answer_question_with_context(question, chunks)
    
    # 3. Format citations
    citations = []
    for chunk in chunks:
        citations.append(Citation(
            source=chunk['metadata']['source'],
            section=f"chunk {chunk['metadata']['chunk_index']}",
            relevant_text=chunk['text']
        ))
        
    return AnswerResponse(
        question=question,
        answer=answer,
        citations=citations,
        confidence_note=f"Based on {len(chunks)} retrieved document chunks."
    )
