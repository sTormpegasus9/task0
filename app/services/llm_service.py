import json
import logging
from openai import AsyncOpenAI
from app.config import get_settings

logger = logging.getLogger(__name__)

async def get_groq_client() -> AsyncOpenAI:
    settings = get_settings()
    return AsyncOpenAI(
        api_key=settings.GROQ_API_KEY,
        base_url=settings.GROQ_BASE_URL,
    )

async def generate_reconciliation_narrative(reconciliation_data: dict) -> str:
    """
    Uses Groq LLM to generate a 3-5 sentence narrative based on the already calculated reconciliation data.
    Strict prompt constraints to prevent hallucination or external analysis.
    """
    settings = get_settings()
    
    try:
        client = await get_groq_client()
        
        prompt = f"""
You are an objective reporting assistant. Given the following reconciliation data between declared plastic and procured plastic, write a 3 to 5 sentence human-readable narrative summarizing the findings.
DO NOT perform any calculations. DO NOT add any information outside of the provided data. 
State whether the producer is compliant or if discrepancies were found. 

Data:
{json.dumps(reconciliation_data, indent=2)}
"""

        response = await client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                {"role": "system", "content": "You are a concise, factual reporting assistant."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=300
        )
        
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"Error calling Groq for narrative: {e}")
        return "Narrative generation failed due to an internal service error."

async def answer_question_with_context(question: str, context_chunks: list[dict]) -> str:
    """
    Uses Groq LLM to answer a question strictly based on the provided context.
    Anti-hallucination constraint strictly enforced.
    """
    settings = get_settings()
    
    context_text = "\n\n---\n\n".join([f"Source: {c['metadata']['source']} (Section {c['metadata']['chunk_index']})\n{c['text']}" for c in context_chunks])
    
    prompt = f"""
Context Documents:
{context_text}

---
Based on the context documents above, please answer the following question:
Question: {question}

Instructions:
- If the context documents contain the answer, provide it clearly and concisely.
- If the answer is NOT explicitly stated in the context documents, reply exactly with: "I do not know based on the provided documents".
- Do not use any external knowledge.
"""

    try:
        client = await get_groq_client()
        response = await client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                {"role": "system", "content": "You are a precise assistant that follows instructions perfectly."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.0, # Zero temperature for deterministic behavior
            max_tokens=300
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"Error calling Groq for QA: {e}")
        return "QA generation failed due to an internal service error."

