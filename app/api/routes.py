"""
API Routes Module for Rezolve AI Backend.

Provides multi-user conversational session state tracking, automated lead 
capture pipelines, and direct-to-memory administrative ingestion streams 
bypassing local disk infrastructure. Optimized for local CPU operations 
with safe concurrent Llama inference queueing.
"""

import os
import re
import logging
import asyncio
import requests
from typing import List, Tuple, Dict, Any
from dotenv import load_dotenv

from fastapi import APIRouter, HTTPException, UploadFile, File, status, Request, Query, Depends
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from llama_cpp import Llama
from qdrant_client import QdrantClient, models
from fastembed import TextEmbedding, SparseTextEmbedding
from flashrank import Ranker, RerankRequest

from core.scraper import PureTextRAGScraper
from db.qdrant_ingest import VectorDBIngestor
from core.docu_parser import DocumentRAGParser

# Relational Database Access Layer Imports
from sqlalchemy.orm import Session as DBSession
from db.database import get_db
from db.models import Session as DBSessionModel, Lead, ChatHistory

# -------------------------------------------------------------------------
# Environment & Configuration Setup
# -------------------------------------------------------------------------
load_dotenv()
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN")
WHATSAPP_PHONE_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID")
WHATSAPP_VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN", "6381122175@aravind")

router = APIRouter()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QDRANT_STORAGE_DIR = os.path.join(BASE_DIR, "db", "qdrant_local_db")
COLLECTION_NAME = "rezolve_ai_knowledge"
LLM_MODEL_PATH = os.path.join(BASE_DIR, "models", "Llama-3.2-3B-Instruct-Q4_K_M.gguf")

# Global Event Loop Concurrency Lock for Llama CPU Protection
LLM_INFERENCE_LOCK = None

# Global Service Infrastructure Core Initialization
try:
    logging.info("Initializing Global AI Subsystems (Qdrant, FastEmbed, FlashRank, Llama.cpp)...")
    client = QdrantClient(path=QDRANT_STORAGE_DIR)
    
    dense_model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
    sparse_model = SparseTextEmbedding(model_name="Qdrant/bm25")
    
    ranker = Ranker(
        model_name="ms-marco-MiniLM-L-12-v2",
        cache_dir=os.path.join(BASE_DIR, "db", "flashrank_cache")
    )
    
    llm = Llama(
        model_path=LLM_MODEL_PATH,
        n_ctx=3072,
        n_threads=8,
        n_batch=512,
        verbose=False
    )
except Exception as e:
    logging.critical(f"Critical Subsystem Initialization Failure: {e}", exc_info=True)
    client, dense_model, sparse_model, ranker, llm = None, None, None, None, None


# -------------------------------------------------------------------------
# Pydantic Schemas
# -------------------------------------------------------------------------
class ChatRequest(BaseModel):
    """
    Validation validation layout schema for active chat sessions.
    """
    question: str = Field(..., description="The direct text query string input from the user session context.")
    session_id: str = Field(..., description="Dynamic browser token identifier mapping active session tracks.")


class ChatResponse(BaseModel):
    """
    Standard layout tracking return object mapping conversational answers.
    """
    question: str = Field(..., description="The original raw input question asked by the user.")
    answer: str = Field(..., description="The synthetically constructed answer context string sequence.")
    sources: List[str] = Field(default=[], description="Explicit source identification nodes matching verification passes.")


class ScrapeRequest(BaseModel):
    """
    Administrative parameters model configuration for structural runtime domain scrapes.
    """
    url: str = Field(..., description="The complete verified root domain or target endpoint address string.")


class GenericResponse(BaseModel):
    """
    Operational fallback confirmation blueprint formatting operational responses.
    """
    status: str = Field(..., description="Operational code classification status string (e.g., 'success').")
    message: str = Field(..., description="Granular analytical tracking context parameter detail payload.")


# -------------------------------------------------------------------------
# Utility Functions
# -------------------------------------------------------------------------
def clean_chunk_text(text: str) -> str:
    """
    Removes processing noise sequences and layout parameters from database chunks.

    Args:
        text (str): Raw string slice retrieved from storage partitions.

    Returns:
        str: Sanitized pure context context window text strings.
    """
    text = re.sub(r'\[\s*([^\]]+?)\s*\]\s*\([^)]*\)', r'\1', text)
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^\s*0\d\s*$', '', text, flags=re.MULTILINE)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


# -------------------------------------------------------------------------
# Core AI Architecture Execution Logic
# -------------------------------------------------------------------------
async def generate_rag_response(user_question: str, history: List[Dict[str, str]]) -> Tuple[str, List[str]]:
    """
    Generates hybrid vectors, validates semantic indices inside Qdrant configurations, 
    applies ranking filters via FlashRank, and routes tasks safely into a thread-safe 
    concurrency queue lock to prevent local CPU overload.

    Args:
        user_question (str): Text request sequence passed directly from active channel flows.
        history (List[Dict[str, str]]): List containing sliding conversational frame state maps.

    Returns:
        Tuple[str, List[str]]: Returns a tuple containing the generated text response paired with verified sources.
    """
    global LLM_INFERENCE_LOCK
    
    if not all([client, dense_model, sparse_model, ranker, llm]):
        return "Critical backend services are currently offline.", []

    # Lazily initialize the lock inside the running async event loop context
    if LLM_INFERENCE_LOCK is None:
        LLM_INFERENCE_LOCK = asyncio.Lock()

    try:
        # Step 1: Extract Semantic Vector Frame Lookups
        try:
            dense_generator = dense_model.embed([user_question])
            dense_vector = next(dense_generator).tolist()

            sparse_generator = sparse_model.embed([user_question])
            sparse_result = next(sparse_generator)
            sparse_vector = models.SparseVector(
                indices=sparse_result.indices.tolist(),
                values=sparse_result.values.tolist()
            )
        except Exception as vec_err:
            logging.error(f"In-Memory Vector Frame Construction Exception: {vec_err}")
            return "Internal embedding generation failed.", []

        # Step 2: Query Reciprocal Rank Fusion Matrix Partitions
        try:
            hybrid_results = client.query_points(
                collection_name=COLLECTION_NAME,
                prefetch=[
                    models.Prefetch(query=dense_vector, using="dense", limit=10),
                    models.Prefetch(query=sparse_vector, using="sparse", limit=10)
                ],
                query=models.FusionQuery(fusion=models.Fusion.RRF),
                limit=10,
                with_payload=True
            )
        except Exception as qdrant_err:
            logging.error(f"Vector Database Matrix Resolution Error: {qdrant_err}")
            return "Database retrieval failed.", []

        if not hybrid_results.points:
            return "I apologize, but I don't have that specific information in my knowledge base at the moment. Is there anything else about Rezolve AI I can help you with?", []

        # Step 3: Compute Context Rerank Matrices via Cross-Encoders
        passages = [
            {"id": pt.id, "text": pt.payload.get("contextual_text", ""), "meta": pt.payload}
            for pt in hybrid_results.points
        ]
        reranked_results = ranker.rerank(RerankRequest(query=user_question, passages=passages))
        
        scored_chunks = [r for r in reranked_results[:5] if r.get("score", 0) > 0.10]
        top_chunks = scored_chunks[:3] if scored_chunks else reranked_results[:1]

        # Step 4: Context Filtering and Assembly Paths
        retrieved_contexts = []
        sources_used = set()
        for result in top_chunks:
            payload = result.get("meta", {})
            source = payload.get("source_file", "Unknown Document")
            context_string = payload.get("raw_text", payload.get("contextual_text", ""))
            cleaned_context = clean_chunk_text(context_string)
            
            if cleaned_context:
                retrieved_contexts.append(f"[Source: {source}]\n{cleaned_context}")
                sources_used.add(source)

        if not retrieved_contexts:
            return "I apologize, but I don't have that specific information in my knowledge base at the moment. Is there anything else about Rezolve AI I can help you with?", []

        combined_context = "\n\n---\n\n".join(retrieved_contexts)

        # Step 5: Inject Generative Instructions Framework Parameters
        system_prompt = f"""You are Rezolve AI's friendly and professional AI assistant. Use the information below to answer the user's question.
If the provided context does not contain the answer, politely apologize and state that you don't have that specific information right now, and ask if there is anything else you can help with. Do not respond with a robotic "I don't have that information".

{combined_context}"""

        messages = [{"role": "system", "content": system_prompt}]
        
        for msg in history[-4:]:
            messages.append({"role": msg["role"], "content": msg["content"]})
            
        messages.append({"role": "user", "content": user_question})

        # Step 6: FIFO Concurrency Guard Queueing for Local CPU Protection
        # Even if multiple users request answers simultaneously, they safely queue here.
        async with LLM_INFERENCE_LOCK:
            logging.info("Acquired CPU lock for Llama inference frame processing.")
            try:
                ai_response = await asyncio.to_thread(
                    llm.create_chat_completion,
                    messages=messages,
                    max_tokens=400,
                    temperature=0.3,
                    top_p=0.9,
                    repeat_penalty=1.1,
                    stop=["<|eot_id|>", "<|end_of_text|>", "\n\n\n"]
                )
                final_answer = ai_response["choices"][0]["message"]["content"].strip()
                return final_answer, list(sources_used)
            except Exception as llm_err:
                logging.error(f"Local CPU Execution Engine Runtime Fault: {llm_err}")
                return "LLM response generation failed.", []

    except Exception as general_fault:
        logging.critical(f"Unhandled critical system processing exception inside AI layer: {general_fault}", exc_info=True)
        return "An unexpected critical error occurred.", []


# -------------------------------------------------------------------------
# Conversational Lead Manager State Machine Pipeline Engine
# -------------------------------------------------------------------------
async def process_user_state_message(
    session_id: str, 
    platform: str, 
    user_msg: str, 
    db: DBSession
) -> Tuple[str, List[str]]:
    """
    Manages explicit track flags per session entity, intercepting data flows to capture 
    user data entries sequentially inside PostgreSQL partitions before enabling full conversations.

    Args:
        session_id (str): Unique validation identity address string matching channel entities.
        platform (str): Operational delivery target channel tracking flag ('web' or 'whatsapp').
        user_msg (str): Clean text string representation context containing user parameters.
        db (DBSession): Thread-safe database context reference instance mapped via FastAPI injectors.

    Returns:
        Tuple[str, List[str]]: Returns matching workflow string results along with tracked verification parameters.
    """
    session = db.query(DBSessionModel).filter(DBSessionModel.session_id == session_id).first()
    if not session:
        session = DBSessionModel(session_id=session_id, platform=platform, state="NEW")
        db.add(session)
        db.commit()
        db.refresh(session)

    lead = db.query(Lead).filter(Lead.session_id == session_id).first()
    if not lead:
        lead = Lead(session_id=session_id)
        db.add(lead)
        db.commit()
        db.refresh(lead)

    # --- PROCEDURAL STATE SEGMENTATION TRANSITIONS ---
    if session.state == "NEW":
        lead.initial_inquiry = user_msg
        rag_ans, sources = await generate_rag_response(user_msg, [])
        appended_answer = (
            f"{rag_ans}\n\n"
            "To assist you further, could you please provide your name?"
        )
        db.add(ChatHistory(session_id=session_id, role="user", content=user_msg))
        db.add(ChatHistory(session_id=session_id, role="assistant", content=appended_answer))
        session.state = "ASKED_NAME"
        db.commit()
        return appended_answer, sources

    elif session.state == "ASKED_NAME":
        lead.name = user_msg
        followup_msg = f"Thank you, {user_msg}! Could you please provide your email address next?"
        db.add(ChatHistory(session_id=session_id, role="user", content=user_msg))
        db.add(ChatHistory(session_id=session_id, role="assistant", content=followup_msg))
        session.state = "ASKED_EMAIL"
        db.commit()
        return followup_msg, []

    elif session.state == "ASKED_EMAIL":
        lead.email = user_msg
        followup_msg = "Got it! Lastly, what is your phone number so our team can follow up?"
        db.add(ChatHistory(session_id=session_id, role="user", content=user_msg))
        db.add(ChatHistory(session_id=session_id, role="assistant", content=followup_msg))
        session.state = "ASKED_PHONE"
        db.commit()
        return followup_msg, []

    elif session.state == "ASKED_PHONE":
        lead.phone = user_msg
        followup_msg = "Perfect! Your profile has been saved. Feel free to continue asking me anything about Rezolve AI!"
        db.add(ChatHistory(session_id=session_id, role="user", content=user_msg))
        db.add(ChatHistory(session_id=session_id, role="assistant", content=followup_msg))
        session.state = "CHATTING"
        db.commit()
        return followup_msg, []

    else:
        # Standard Operating Active Route: 'CHATTING'
        history_records = db.query(ChatHistory).filter(ChatHistory.session_id == session_id).order_by(ChatHistory.timestamp.asc()).all()
        mapped_history = [{"role": record.role, "content": record.content} for record in history_records]
        
        rag_ans, sources = await generate_rag_response(user_msg, mapped_history)
        db.add(ChatHistory(session_id=session_id, role="user", content=user_msg))
        db.add(ChatHistory(session_id=session_id, role="assistant", content=rag_ans))
        db.commit()
        return rag_ans, sources


# -------------------------------------------------------------------------
# Web UI Endpoint Interface
# -------------------------------------------------------------------------
@router.post("/chat", response_model=ChatResponse, summary="Query AI Knowledge Base")
async def web_chat_endpoint(request: ChatRequest, db: DBSession = Depends(get_db)):
    """
    HTTP POST interface processing front-end browser conversations through the relational state machine.
    """
    logging.info(f"Processing Web UI chat query for Session [{request.session_id}]: '{request.question}'")
    
    answer, sources = await process_user_state_message(
        session_id=request.session_id,
        platform="web",
        user_msg=request.question,
        db=db
    )
    
    error_states = [
        "Critical backend services are currently offline.",
        "Internal embedding generation failed.",
        "Database retrieval failed.",
        "LLM response generation failed.",
        "An unexpected critical error occurred."
    ]
    
    if answer in error_states:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=answer)
        
    return ChatResponse(question=request.question, answer=answer, sources=sources)


# -------------------------------------------------------------------------
# WhatsApp Channel Webhook Integration Interface
# -------------------------------------------------------------------------
@router.get("/webhook/whatsapp", summary="Verify Meta Webhook Handshake")
async def verify_whatsapp_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
    hub_verify_token: str = Query(None, alias="hub.verify_token")
):
    """
    Handles inline cryptographic route validation handshakes sent from Meta validation security nodes.
    """
    if hub_mode == "subscribe" and hub_verify_token == WHATSAPP_VERIFY_TOKEN:
        logging.info("WhatsApp Webhook handshake parameters verified by Meta Security.")
        return PlainTextResponse(content=hub_challenge)
    
    logging.warning("Failed signature token assertion inside webhook routing entry.")
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid verification token parameters.")


@router.post("/webhook/whatsapp", summary="Receive Realtime WhatsApp Payloads")
async def receive_whatsapp_message(request: Request, db: DBSession = Depends(get_db)):
    """
    Decodes transactional real-time text structures sent down from WhatsApp Business account clusters.
    """
    try:
        body = await request.json() 
        
        if body.get("object") == "whatsapp_business_account":
            if "entry" in body and "changes" in body["entry"][0]:
                value = body["entry"][0]["changes"][0]["value"]
                
                if "messages" in value:
                    message = value["messages"][0]
                    phone_number = message["from"] 
                    
                    if message.get("type") == "text":
                        message_text = message["text"]["body"]
                        logging.info(f"Processing real-time WhatsApp payload sequence tracking identifier: +{phone_number}")

                        answer, sources = await process_user_state_message(
                            session_id=phone_number,
                            platform="whatsapp",
                            user_msg=message_text,
                            db=db
                        )

                        send_whatsapp_message(phone_number, answer)
                        
        return {"status": "ok"}
    except Exception as e:
        logging.error(f"Critical interruption processing inbound Meta WhatsApp payload frame: {e}", exc_info=True)
        return {"status": "error"}


def send_whatsapp_message(to_number: str, text: str) -> None:
    """
    Transmits responsive text configurations to targeted phones using the Meta Graph REST API network.
    """
    if not WHATSAPP_TOKEN or not WHATSAPP_PHONE_ID:
        logging.error("Meta Rest API connection block missing core variable context maps inside configuration profiles.")
        return

    url = f"https://graph.facebook.com/v18.0/{WHATSAPP_PHONE_ID}/messages"
    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json"
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "text",
        "text": {"body": text}
    }

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        response.raise_for_status()
    except Exception as e:
        logging.error(f"Rest API execution engine failed transmission verification loop parameters for destination +{to_number}: {e}")


# -------------------------------------------------------------------------
# Admin In-Memory Data Ingestion Endpoints (Phase 3 Optimized)
# -------------------------------------------------------------------------
@router.post("/admin/scrape", response_model=GenericResponse, summary="Trigger Dynamic Scrape Ingestion Flow")
async def trigger_website_scrape(request: ScrapeRequest):
    """
    Dispatches crawler targets across isolated loops, writing extracted structural 
    markdown data models directly into core memory database array blocks.
    """
    logging.info(f"Admin request initializing memory crawler pass targeted on context parameter URL: {request.url}")
    try:
        # Initialize direct database configuration engine tracking rows
        ingestor = VectorDBIngestor()
        
        # Pass memory-referenced vector dependencies directly to structural crawl operations
        scraper = PureTextRAGScraper(domain=request.url, ingestor=ingestor)
        await scraper.execute_pipeline()

        return GenericResponse(status="success", message=f"Successfully crawled and ingested {request.url} directly into vector space.")
    except Exception as e:
        logging.error(f"In-Memory web scraping operational routine failure execution exception: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/admin/upload-document", response_model=GenericResponse, summary="Process Flat File Upload Ingestion")
async def upload_and_parse_document(file: UploadFile = File(...)):
    """
    Reads pure text/markdown streams from flat file upload formats, indexing vectors directly in RAM.
    """
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing parameter payload target specification properties.")

    logging.info(f"Admin parsing operational input source properties matching tracking metadata parameter target: {file.filename}")
    try:
        file_bytes = await file.read()
        
        supported_complex_extensions = (".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".csv", ".rtf", ".png", ".jpg", ".jpeg")
        filename_lower = file.filename.lower()

        if filename_lower.endswith((".txt", ".md")):
            content = file_bytes.decode("utf-8")
        elif filename_lower.endswith(supported_complex_extensions):
            parser = DocumentRAGParser()
            content = parser.parse_uploaded_bytes(file.filename, file_bytes)
            if not content or not content.strip():
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No readable text could be extracted from the document.")
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, 
                detail=f"Unsupported file format: {file.filename}. Please upload a text, markdown, or common document/image file."
            )

        ingestor = VectorDBIngestor()
        ingestor.process_and_ingest_memory(file.filename, content)
        return GenericResponse(status="success", message=f"Document '{file.filename}' parsed and integrated completely via RAM memory.")
            
    except HTTPException as http_ex:
        raise http_ex
    except Exception as e:
        logging.error(f"Flat file processing pipeline encountered an internal mapping anomaly sequence: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/admin/sync-database", response_model=GenericResponse, summary="Synchronize Vector Context Parameters")
async def force_database_sync():
    """
    Legacy sync endpoint bypassed due to direct-to-memory architecture pipeline updates.
    """
    logging.info("Admin forced structural vector sync block verification check pass manually.")
    return GenericResponse(status="success", message="Manual disk synchronizations are obsolete. Storage is managed dynamically inside memory streams.")