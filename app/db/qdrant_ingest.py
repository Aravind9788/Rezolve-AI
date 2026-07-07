"""
Hybrid Contextual RAG Ingestion Pipeline (In-Memory Optimized).

Handles document chunking, LLM contextual summarization via llama.cpp, 
Dense Embeddings, and BM25 Sparse Embeddings for Hybrid Search operations.
Optimized for RAM-direct CPU execution, eliminating disk I/O.
"""

import os
import uuid
import re
import logging
from typing import List, Tuple, Any

from llama_cpp import Llama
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

# Configure logging
logging.basicConfig(
    level=logging.INFO, 
    format="%(asctime)s [%(levelname)s] %(message)s"
)

# Environment configuration
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QDRANT_STORAGE_DIR = os.path.join(BASE_DIR, "db", "qdrant_local_db")
LLM_MODEL_PATH = os.path.join(BASE_DIR, "models", "Llama-3.2-3B-Instruct-Q4_K_M.gguf")


class VectorDBIngestor:
    """
    Manages the direct-to-memory ingestion of documents into Qdrant.
    
    Configured for Hybrid Search using native CPU FastEmbed models and 
    a local GGUF LLM for contextual chunk summarization.
    """

    def __init__(self, collection_name: str = "resolve_ai_knowledge") -> None:
        """
        Initializes storage, Qdrant client, embedding models, and the LLM.
        """
        self.collection_name = collection_name
        os.makedirs(QDRANT_STORAGE_DIR, exist_ok=True)
        
        try:
            self.client = QdrantClient(path=QDRANT_STORAGE_DIR)
            
            logging.info("Initializing FastEmbed embedding models...")
            self.dense_model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
            self.sparse_model = SparseTextEmbedding(model_name="Qdrant/bm25")
            
            logging.info("Initializing contextual LLM framework...")
            self.llm = Llama(
                model_path=LLM_MODEL_PATH,
                n_ctx=3072, 
                n_threads=8, 
                verbose=False
            )
            
            # Ensure collection exists immediately in memory mode
            self._ensure_collection()
            
        except Exception as e:
            logging.critical(f"Failed to initialize ingestor dependencies: {e}", exc_info=True)
            raise RuntimeError(f"Initialization failure: {e}")

    def _ensure_collection(self) -> None:
        """
        Creates the Qdrant collection if it does not already exist.
        Matches vector configuration to the 'bge-small-en-v1.5' (384 dimensions).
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
        Segments raw text strings into structurally optimized contextual chunks directly in RAM.
        """
        # Strip structural front-matter metadata tags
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

    def _generate_context_with_llm(self, full_doc: str, chunk_txt: str) -> str:
        """
        Generates a contextual summary for a chunk using the local LLM.
        """
        prompt = (
            f"<document>\n{full_doc[:1500]}...\n</document>\n\n"
            f"Here is a chunk:\n<chunk>\n{chunk_txt}\n</chunk>\n\n"
            "Give a short, 1 sentence summary explaining what this chunk is about in the context of the whole document. Do not answer questions."
        )
        try:
            response = self.llm.create_chat_completion(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=50,
                temperature=0.0
            )
            return response["choices"][0]["message"]["content"].strip()
        except Exception as e:
            logging.warning(f"Contextual generation failed. Defaulting to fallback. Error: {e}")
            return "General context from document."

    def _clean_for_embedding(self, text: str) -> str:
        """
        Strips markdown formatting noise (links, URLs, header markers) from text
        before embedding, so vectors represent pure semantic content.
        """
        text = re.sub(r'\[\s*([^\]]+?)\s*\]\s*\([^)]*\)', r'\1', text)
        text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()

    def process_and_ingest_memory(self, source_name: str, raw_content: str) -> int:
        """
        The main public function. Takes a raw string in RAM, chunks it, embeds it, 
        and directly upserts it to Qdrant without ever touching the hard drive.
        """
        logging.info(f"Processing in-memory ingestion for: {source_name}")
        _, full_content, chunks = self.chunk_raw_text(source_name, raw_content)
        
        if not chunks:
            logging.warning(f"No processable chunks found in {source_name}.")
            return 0

        points = []
        for idx, chunk in enumerate(chunks):
            header_context = " > ".join(chunk.metadata.values()) if chunk.metadata else "General Content"
            logging.info(f"Processing chunk {idx + 1}/{len(chunks)} for {source_name}")
            
            enriched_content = chunk.page_content
            if chunk.metadata:
                header_prefix = " | ".join(chunk.metadata.values())
                enriched_content = f"{header_prefix}\n{chunk.page_content}"
            
            clean_content = self._clean_for_embedding(enriched_content)
            ai_context = self._generate_context_with_llm(full_content, clean_content)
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

        # Batch upsert to Qdrant
        if points:
            try:
                batch_size = 100
                for i in range(0, len(points), batch_size):
                    batch = points[i:i + batch_size]
                    self.client.upsert(collection_name=self.collection_name, points=batch)
                logging.info(f"Successfully upserted {len(points)} chunks for {source_name}.")
            except Exception as e:
                logging.critical(f"Bulk upsert failed: {e}", exc_info=True)
                
        return len(points)