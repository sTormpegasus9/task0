import asyncio
from app.services.rag_service import search_corpus, init_rag_pipeline
from app.services.llm_service import answer_question_with_context

async def main():
    init_rag_pipeline()
    chunks = search_corpus("what is greenpack compliance assistant", n_results=3)
    print("Chunks found:", len(chunks))
    res = await answer_question_with_context("what is greenpack compliance assistant", chunks)
    print("Result:", res)

if __name__ == "__main__":
    asyncio.run(main())
