"""
Hybrid Contextual RAG Ingestion Pipeline for Nexus AI.
Handles document chunking, contextual summarization, dense embedding,
and sparse BM25 embedding directly in RAM for Qdrant vector storage.
"""

import os
import uuid
import re
import logging
import requests
from typing import List, Tuple, Any, Optional, Dict

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, 
    VectorParams, 
    PointStruct, 
    SparseVectorParams, 
    SparseVector
)
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
from fastembed import TextEmbedding, SparseTextEmbedding

logging.basicConfig(
    level=logging.INFO, 
    format="%(asctime)s [%(levelname)s] %(message)s"
)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QDRANT_STORAGE_DIR = os.path.join(BASE_DIR, "db", "qdrant_local_db")
DEFAULT_COLLECTION_NAME = "nexus_ai_knowledge"

AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY")
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_OPENAI_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4o-mini")
AZURE_OPENAI_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-08-01-preview")


class VectorDBIngestor:
    """
    Manages in-memory document parsing, semantic chunking, and dual-vector embedding.
    Directly upserts dense and BM25 sparse vectors into local Qdrant collections.
    """

    def __init__(
        self, 
        collection_name: str = DEFAULT_COLLECTION_NAME,
        client: Optional[QdrantClient] = None,
        dense_model: Optional[TextEmbedding] = None,
        sparse_model: Optional[SparseTextEmbedding] = None
    ) -> None:
        """
        Initializes local vector storage directories, Qdrant client, and FastEmbed models.
        Reuses shared client and embedding references to avoid duplicate locks and RAM usage.
        """
        self.collection_name = collection_name
        os.makedirs(QDRANT_STORAGE_DIR, exist_ok=True)
        
        try:
            self.client = client if client is not None else QdrantClient(path=QDRANT_STORAGE_DIR)
            self.dense_model = dense_model if dense_model is not None else TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
            self.sparse_model = sparse_model if sparse_model is not None else SparseTextEmbedding(model_name="Qdrant/bm25")
            self._ensure_collection()
            
        except Exception as e:
            logging.critical(f"Failed to initialize ingestor dependencies: {e}", exc_info=True)
            raise RuntimeError(f"Initialization failure: {e}")


    def _ensure_collection(self) -> None:
        """
        Verifies existence of target Qdrant collection or provisions a new hybrid schema.
        Configures 384-dimensional cosine distance for dense vectors alongside BM25 sparse vectors.
        """
        if not self.client.collection_exists(self.collection_name):
            logging.info(f"Creating Hybrid Qdrant collection: {self.collection_name}")
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config={
                    "dense": VectorParams(size=384, distance=Distance.COSINE) 
                },
                sparse_vectors_config={
                    "sparse": SparseVectorParams()
                }
            )

    def chunk_raw_text(self, source_name: str, content: str) -> Tuple[str, str, List[Any]]:
        """
        Splits raw markdown documents across header hierarchies and character boundaries.
        Extracts structural frontmatter metadata and filters out invalid or trivial fragments.
        """
        if content.startswith("---"):
            try:
                parts = content.split("---", 2)
                if len(parts) >= 3:
                    content = parts[2].strip()
            except Exception as e:
                logging.warning(f"Failed to clear front-matter on {source_name}: {e}")

        try:
            markdown_splitter = MarkdownHeaderTextSplitter(
                headers_to_split_on=[
                    ("#", "H1"), ("##", "H2"), ("###", "H3"),
                    ("####", "H4"), ("#####", "H5"), ("######", "H6")
                ]
            )
            header_splits = markdown_splitter.split_text(content)
            
            text_splitter = RecursiveCharacterTextSplitter(chunk_size=1200, chunk_overlap=150)
            raw_chunks = text_splitter.split_documents(header_splits)
            
            valid_chunks: List[Any] = []
            for chunk in raw_chunks:
                clean_text = chunk.page_content.strip()
                header_text = " ".join(chunk.metadata.values()) if chunk.metadata else ""
                combined_length = len(f"{header_text} {clean_text}".strip())
                if combined_length > 20 and not clean_text.startswith("source_url:"):
                    valid_chunks.append(chunk)
                    
            return source_name, content, valid_chunks

        except Exception as e:
            logging.error(f"Error executing text splitting pipelines for {source_name}: {e}")
            return source_name, content, []

    def _generate_context_with_llm(self, full_doc: str, chunk_txt: str, header_context: str) -> str:
        """
        Generates a concise single-sentence contextual summary for a document chunk.
        Uses Azure OpenAI cloud service if configured or structured contextual metadata.
        """
        if not (AZURE_OPENAI_API_KEY and AZURE_OPENAI_ENDPOINT):
            return f"Context from section: {header_context}" if header_context else "Knowledge context from document."

        endpoint = AZURE_OPENAI_ENDPOINT.rstrip('/')
        url = f"{endpoint}/openai/deployments/{AZURE_OPENAI_DEPLOYMENT}/chat/completions?api-version={AZURE_OPENAI_VERSION}"
        headers = {
            "Content-Type": "application/json",
            "api-key": AZURE_OPENAI_API_KEY
        }
        prompt = (
            f"<document>\n{full_doc[:1200]}...\n</document>\n\n"
            f"Here is a chunk:\n<chunk>\n{chunk_txt}\n</chunk>\n\n"
            "Give a short 1 sentence summary explaining what this chunk is about in the context of the whole document."
        )
        payload = {
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.0,
            "max_tokens": 50
        }
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=8)
            if response.status_code == 200:
                data = response.json()
                return data["choices"][0]["message"]["content"].strip()
            return f"Context from section: {header_context}"
        except Exception:
            return f"Context from section: {header_context}"

    def _clean_for_embedding(self, text: str) -> str:
        """
        Sanitizes raw markdown formatting artifacts, links, and repeated linebreaks.
        Ensures vector embeddings capture clean semantic information without syntactic noise.
        """
        text = re.sub(r'\[\s*([^\]]+?)\s*\]\s*\([^)]*\)', r'\1', text)
        text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()

    def process_and_ingest_memory(self, source_name: str, raw_content: str, session_id: str = "global") -> int:
        """
        Orchestrates direct-to-memory chunking, dual embedding, and batch upsert into Qdrant.
        Attaches session token identifiers to vector payloads for ephemeral test isolation.
        """
        logging.info(f"Processing in-memory ingestion for: {source_name} (Session: {session_id})")
        _, full_content, chunks = self.chunk_raw_text(source_name, raw_content)
        
        if not chunks:
            logging.warning(f"No processable chunks found in {source_name}.")
            return 0

        points = []
        for idx, chunk in enumerate(chunks):
            header_context = " > ".join(chunk.metadata.values()) if chunk.metadata else "General Content"
            
            enriched_content = chunk.page_content
            if chunk.metadata:
                header_prefix = " | ".join(chunk.metadata.values())
                enriched_content = f"{header_prefix}\n{chunk.page_content}"
            
            clean_content = self._clean_for_embedding(enriched_content)
            ai_context = self._generate_context_with_llm(full_content, clean_content, header_context)
            contextual_text = (
                f"Document: {source_name} | Section: {header_context}\n"
                f"Summary: {ai_context}\n\n"
                f"Content: {clean_content}"
            )
            
            try:
                dense_generator = self.dense_model.embed([contextual_text])
                dense_vector = next(dense_generator).tolist()
                
                sparse_generator = self.sparse_model.embed([contextual_text])
                sparse_result = next(sparse_generator)
                sparse_vector = SparseVector(
                    indices=sparse_result.indices.tolist(),
                    values=sparse_result.values.tolist()
                )

                points.append(
                    PointStruct(
                        id=str(uuid.uuid4()),
                        vector={"dense": dense_vector, "sparse": sparse_vector},
                        payload={
                            "session_id": session_id,
                            "source_file": source_name,
                            "headers": header_context,
                            "ai_summary_context": ai_context,
                            "raw_text": clean_content, 
                            "contextual_text": contextual_text
                        }
                    )
                )
            except Exception as e:
                logging.error(f"Vector creation failed for chunk {idx} in {source_name}: {e}")

        if points:
            try:
                batch_size = 100
                for i in range(0, len(points), batch_size):
                    batch = points[i:i + batch_size]
                    self.client.upsert(collection_name=self.collection_name, points=batch)
                logging.info(f"Successfully upserted {len(points)} chunks for {source_name} (Session: {session_id}).")
            except Exception as e:
                logging.critical(f"Bulk upsert failed: {e}", exc_info=True)
                
        return len(points)

    def clear_session_vectors(self, session_id: str) -> bool:
        """
        Deletes all vector points tagged with a specific session identifier.
        Ensures complete memory sandbox resetting when the user refreshes or leaves.
        """
        if not session_id or session_id == "global":
            return False
        try:
            from qdrant_client.models import Filter, FieldCondition, MatchValue, FilterSelector
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=FilterSelector(
                    filter=Filter(
                        must=[
                            FieldCondition(
                                key="session_id",
                                match=MatchValue(value=session_id)
                            )
                        ]
                    )
                )
            )
            logging.info(f"Cleared session sandbox vectors for Session [{session_id}]")
            return True
        except Exception as e:
            logging.error(f"Failed to delete session vectors for {session_id}: {e}")
            return False