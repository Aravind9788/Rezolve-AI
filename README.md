<div align="center">

# Rezolve AI

**Enterprise-grade RAG Chatbot Backend · Hybrid Search · Local LLM · Omnichannel**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100%2B-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Qdrant](https://img.shields.io/badge/Qdrant-Vector%20DB-DC143C?style=flat-square)](https://qdrant.tech/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Relational%20DB-336791?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)](LICENSE)

</div>

---

Rezolve AI is an enterprise-grade AI chatbot backend built on a **Hybrid Contextual Retrieval-Augmented Generation (RAG)** architecture. It is optimized for in-memory ingestion, CPU-based local LLM inference, conversational state tracking, and multi-channel routing across Web and WhatsApp.

---

## Features

| Feature | Description |
|---|---|
| **Contextual Advanced RAG** | State-of-the-art contextual chunking with LLM-generated summaries per chunk. Paired with Hybrid Search (Dense + BM25) using Reciprocal Rank Fusion (RRF) and FlashRank cross-encoder reranking. |
| **In-Memory Ingestion** | Scraped pages and parsed documents are chunked, summarized, and embedded directly into Qdrant — no intermediate files written to disk. |
| **Local LLM Inference** | Fully offline, private inference via `llama-cpp-python` using `Llama-3.2-3B-Instruct-Q4_K_M.gguf`. Thread-safe queuing prevents CPU overload. |
| **Conversational Lead Manager** | Built-in state machine that collects lead info (Name, Email, Phone) via a conversational funnel before enabling full RAG Q&A. |
| **Omnichannel Support** | Production-ready endpoints for Web UI queries and real-time Meta WhatsApp Webhooks. |
| **Document & OCR Parsing** | Native `LiteParse` integration supporting `.pdf`, `.docx`, images, and more — streamed as byte-data directly into the pipeline. |

---

## Architecture

```
FastAPI Core
├── PostgreSQL          → ChatHistory · Session states · Lead capture (SQLAlchemy)
├── Qdrant (Local)      → Hybrid vector store (resolve_ai_knowledge collection)
├── Llama.cpp           → Contextual chunk summarization + final chatbot response
└── Crawl4AI            → Dynamic URL discovery, clean markdown extraction
```

---

## Project Structure

```
Rezolve-AI/
│
├── app/
│   ├── api/
│   │   └── routes.py           # FastAPI endpoints, state machine & RAG logic
│   ├── core/
│   │   ├── docu_parser.py      # LiteParse: bytes-to-memory OCR & text extraction
│   │   └── scraper.py          # Async Crawl4AI web scraper
│   ├── db/
│   │   ├── database.py         # SQLAlchemy engine & session factory
│   │   ├── models.py           # DB schemas: Lead, ChatHistory, Session
│   │   └── qdrant_ingest.py    # Chunking, LLM summarization & FastEmbed ingestion
│   ├── models/                 # Local LLM weights (GGUF files)
│   ├── ui/                     # Frontend assets (index.html)
│   ├── main.py                 # FastAPI app definition & middleware
│   └── test_scrapper.py        # Console-based ingestion testing utility
│
├── requirements.txt
└── README.md
```

---

## Setup

### Prerequisites

- Python 3.10+
- PostgreSQL (local or remote)
- C++ build tools *(required for `llama-cpp-python` if no pre-built wheel is available)*

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment

Create a `.env` file in the project root:

```env
DATABASE_URL=postgresql://user:password@localhost/resolve_db
WHATSAPP_TOKEN=your_meta_graph_api_token
WHATSAPP_PHONE_NUMBER_ID=your_whatsapp_phone_id
WHATSAPP_VERIFY_TOKEN=your_custom_webhook_verify_string
```

### 3. Download the LLM Model

Download `Llama-3.2-3B-Instruct-Q4_K_M.gguf` (or any compatible GGUF model) and place it in `app/models/`.

### 4. Start the Server

```bash
cd app
python main.py
```

> **Note:** `reload=False` is enforced by design to prevent Qdrant's local SQLite lock file from being corrupted on hot-reload.

---

## API Reference

### Public

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Serves the Web UI |
| `POST` | `/chat` | Conversational RAG query via lead state machine |
| `GET` | `/webhook/whatsapp` | Meta Webhook verification handshake |
| `POST` | `/webhook/whatsapp` | Real-time WhatsApp payload processor |

### Admin

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/admin/scrape` | Crawl a URL and push content to vector memory |
| `POST` | `/admin/upload-document` | Upload PDF/image/text and ingest via OCR |
| `POST` | `/admin/sync-database` | Status verification endpoint |

---

## Design Philosophy

This backend is built around **data privacy and disk cleanliness**. No intermediate HTML, raw markdown, or temporary PDFs are ever written to disk. Byte-streams flow directly from source — web or upload — through chunking, LLM summarization, and into Qdrant's in-memory collection without touching the filesystem.
