import os
import glob
import logging
import chromadb
from sentence_transformers import SentenceTransformer
from app.config import get_settings

logger = logging.getLogger(__name__)

# Global instances initialized during lifespan
chroma_client = None
collection = None
embedding_model = None

# Relevance threshold: chunks with distance above this are considered irrelevant
RELEVANCE_THRESHOLD = 1.5


def init_rag_pipeline():
    """
    Initializes the embedding model and ChromaDB collection.
    Reads documents from data/rag_corpus, chunks them with overlap, and stores them.
    """
    global chroma_client, collection, embedding_model
    settings = get_settings()

    logger.info("Initializing RAG pipeline (SentenceTransformers + ChromaDB)...")

    try:
        embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
        chroma_client = chromadb.PersistentClient(path=settings.CHROMA_PERSIST_DIR)

        # Use get_or_create_collection to prevent issues with uvicorn reloads
        collection = chroma_client.get_or_create_collection("epr_policy_docs")

        corpus_path = "data/rag_corpus/*.txt"
        files = glob.glob(corpus_path)

        if not files:
            logger.warning(f"No text files found in {corpus_path}")
            return

        documents = []
        metadatas = []
        ids = []

        doc_id = 0
        for file_path in files:
            filename = os.path.basename(file_path)
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()

                # Sentence-aware chunking with overlap for better retrieval
                chunks = _chunk_text_with_overlap(content, chunk_size=300, overlap=50)

                for i, chunk in enumerate(chunks):
                    documents.append(chunk)
                    metadatas.append({"source": filename, "chunk_index": i})
                    ids.append(f"doc_{doc_id}")
                    doc_id += 1

        # Generate embeddings and store
        if documents:
            embeddings = embedding_model.encode(documents).tolist()
            collection.upsert(
                documents=documents,
                embeddings=embeddings,
                metadatas=metadatas,
                ids=ids
            )
            logger.info(f"RAG pipeline initialized with {len(documents)} chunks from {len(files)} files.")

    except Exception as e:
        logger.error(f"Failed to initialize RAG pipeline: {e}")


def _chunk_text_with_overlap(text: str, chunk_size: int = 300, overlap: int = 50) -> list[str]:
    """
    Splits text into character-based chunks with overlap for better context continuity.
    Falls back to paragraph splitting if text is short enough.
    """
    # First split by paragraphs
    paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]

    # If paragraphs are already small enough, use them directly
    if all(len(p) <= chunk_size for p in paragraphs):
        return paragraphs

    # Otherwise, join and re-chunk with overlap
    full_text = " ".join(paragraphs)
    chunks = []
    start = 0
    while start < len(full_text):
        end = start + chunk_size
        chunk = full_text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start = end - overlap

    return chunks if chunks else paragraphs


def search_corpus(query: str, n_results: int = 3) -> list[dict]:
    """
    Embeds the query and searches ChromaDB for the most relevant chunks.
    Applies relevance threshold filtering to avoid returning irrelevant results.
    """
    global collection, embedding_model

    if collection is None or embedding_model is None:
        logger.error("RAG pipeline not initialized")
        return []

    try:
        query_embedding = embedding_model.encode([query]).tolist()
        results = collection.query(
            query_embeddings=query_embedding,
            n_results=n_results
        )

        formatted_results = []
        if results['documents'] and results['documents'][0]:
            for i in range(len(results['documents'][0])):
                distance = results['distances'][0][i] if 'distances' in results and results['distances'] else 0.0

                # Filter out irrelevant chunks by distance threshold
                if distance > RELEVANCE_THRESHOLD:
                    logger.info(f"Filtered out chunk with distance {distance:.3f} (threshold: {RELEVANCE_THRESHOLD})")
                    continue

                formatted_results.append({
                    "text": results['documents'][0][i],
                    "metadata": results['metadatas'][0][i],
                    "distance": distance
                })
        return formatted_results
    except Exception as e:
        logger.error(f"Error during corpus search: {e}")
        return []
