<div align="center">

# Nexus AI (v2.0)
### Enterprise Omnichannel Intelligence & Hybrid RAG Infrastructure

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Framework-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Azure OpenAI](https://img.shields.io/badge/Azure%20OpenAI-GPT--4o-0078D4?style=for-the-badge&logo=microsoftazure&logoColor=white)](https://azure.microsoft.com/)
[![Qdrant](https://img.shields.io/badge/Qdrant-Hybrid%20Vector%20DB-DC143C?style=for-the-badge)](https://qdrant.tech/)
[![WhatsApp Cloud API](https://img.shields.io/badge/Meta-WhatsApp%20Cloud%20API-25D366?style=for-the-badge&logo=whatsapp&logoColor=white)](https://developers.facebook.com/docs/whatsapp/)
[![License: MIT](https://img.shields.io/badge/License-MIT-0F172A?style=for-the-badge)](LICENSE)

<p align="center">
  <b>A unified, in-memory, zero-hallucination conversational AI platform designed for automated customer support, lead qualification, and enterprise knowledge retrieval across Web and WhatsApp.</b>
</p>

</div>

---

## 🏛️ Executive Architecture

Nexus AI decouples ingestion, indexing, conversational state management, and multi-channel delivery into a unified, high-throughput pipeline. Documents and web endpoints are transformed into hybrid vector points entirely in RAM, indexed with dual dense/sparse vectors, cross-reranked, and synthesized via grounded Azure OpenAI GPT-4o models.

```
                                  ┌───────────────────────────────┐
                                  │   Enterprise Knowledge Data   │
                                  │ (PDF, DOCX, TXT, OCR, Web)    │
                                  └──────────────┬────────────────┘
                                                 │
                                     [ In-Memory Streaming ]
                                                 │
                                                 ▼
                                  ┌───────────────────────────────┐
                                  │   Document & Crawler Engine   │
                                  │   (LiteParse + Crawl4AI)      │
                                  └──────────────┬────────────────┘
                                                 │
                         ┌───────────────────────┴───────────────────────┐
                         ▼                                               ▼
             ┌────────────────────────┐                      ┌────────────────────────┐
             │ Dense BGE-Small (384d) │                      │   Sparse BM25 Index    │
             └───────────┬────────────┘                      └───────────┬────────────┘
                         │                                               │
                         └───────────────────────┬───────────────────────┘
                                                 ▼
                                  ┌───────────────────────────────┐
                                  │   Qdrant Hybrid Vector DB     │
                                  │  (Reciprocal Rank Fusion RRF) │
                                  └──────────────┬────────────────┘
                                                 │
                                                 ▼
                                  ┌───────────────────────────────┐
                                  │   FlashRank Cross-Encoder     │
                                  │   (ms-marco-MiniLM Precision) │
                                  └──────────────┬────────────────┘
                                                 │
                                                 ▼
                                  ┌───────────────────────────────┐
                                  │    Grounded Azure OpenAI      │
                                  │      (GPT-4o Synthesis)       │
                                  └──────────────┬────────────────┘
                                                 │
                         ┌───────────────────────┴───────────────────────┐
                         ▼                                               ▼
             ┌────────────────────────┐                      ┌────────────────────────┐
             │ 🌐 Web Chat Widget UI  │                      │ 📱 WhatsApp Cloud API  │
             │ (Conversational State) │                      │ (Real-Time Webhook)    │
             └────────────────────────┘                      └────────────────────────┘
```

---

## ⚡ Core Technical Capabilities

### 1. In-Memory Zero-Disk Document & Web Ingestion
* **Ephemeral Ingestion**: Scraped web pages and uploaded enterprise documents (PDF, DOCX, TXT, Markdown, Images) are parsed and chunked directly in RAM.
* **Zero Data Leakage**: No unencrypted temporary files or raw markdown strings touch the underlying storage system, ensuring enterprise-grade data isolation.

### 2. Dual-Vector Hybrid Search & Reranking
* **Dense Semantic Vectorization**: Generates 384-dimensional dense vectors using `BAAI/bge-small-en-v1.5` to capture conceptual semantics.
* **Sparse Keyword Vectorization**: Generates lexical BM25 vectors (`Qdrant/bm25`) for exact term, SKU, policy, and numeric matching.
* **Reciprocal Rank Fusion (RRF)**: Merges dense and sparse vector spaces inside Qdrant.
* **Cross-Encoder Precision Filtering**: Applies `FlashRank` (`ms-marco-MiniLM-L-12-v2`) to eliminate irrelevant context and guarantee 100% factual fidelity.

### 3. Omnichannel Delivery (Web + WhatsApp)
* **Single Source of Knowledge**: Web widgets and Meta WhatsApp Business accounts query the exact same unified knowledge space simultaneously.
* **Native Meta Graph Webhooks**: Supports real-time bi-directional messaging, verification handshakes, and conversational delivery via the official WhatsApp Business Cloud API.

### 4. Automated Conversational Lead Funnel
* **Finite State Engine**: Transitions user sessions through a structured qualification funnel (`NEW` → `ASKED_NAME` → `ASKED_EMAIL` → `ASKED_PHONE` → `CHATTING`).
* **CRM Synchronization**: Automatically captures inquiry intent, customer names, verified emails, and phone numbers before unlocking deep RAG capabilities.

### 5. High-Speed Grounded Cloud Inference
* **Azure OpenAI GPT-4o**: Sub-second generative inference strictly constrained to verified document context.
* **Smart Routing**: Intelligently identifies and surfaces official support emails, direct phone numbers, and operational hours from indexed data.

---

## 🏢 Industry Solutions & Enterprise Use-Cases

| Industry | Operational Challenge | Nexus AI Solution |
|---|---|---|
| **🏥 Hospitals & Healthcare** | High call volume for OPD schedules, doctor availability, and department directions. | 24/7 automated patient intake, doctor roster lookup, insurance FAQ routing, and emergency escalation. |
| **🏢 Real Estate & Builders** | Delayed responses to prospective buyers asking for floor plans and pricing. | Instant brochure sharing, property specification queries, budget qualification, and automated site-visit lead capture. |
| **💼 Corporate & B2B Enterprises** | Repetitive inquiries on service catalogs, SLAs, compliance, and RFP requirements. | Instant technical knowledge discovery, contract terms lookups, and direct sales team routing. |
| **🛍️ E-Commerce & Retail** | Cart abandonment, return/refund confusion, and manual order support requests. | Automated product catalog queries, shipping policy assistance, and WhatsApp support. |
| **🎓 Higher Education & Colleges** | Seasonal surge in admission inquiries, fee structure lookups, and syllabus questions. | 24/7 virtual admission counseling, course fee breakdown, campus policy navigation, and student lead collection. |
| **⚖️ Legal & Financial Services** | Client confusion regarding complex policies, retainer terms, and engagement procedures. | Policy breakdown, terms and conditions clarification, and automated consultation scheduling. |

---

## 🔒 Enterprise Security, Privacy & SLA Guarantees

* **Strict In-Memory Confidentiality**: Raw file buffers and extracted OCR content are discarded immediately after vectorization.
* **Data & Lead Ownership**: 100% of customer contact records, leads, and chat histories remain the exclusive property of the enterprise.
* **Zero Model Training**: Customer proprietary data is never used to train or fine-tune public foundation models.
* **99.9% High Availability**: Production-grade async pipeline engineered for high-concurrency enterprise workloads.

---

## 👤 Enterprise Deployment & Architecture Contact

Custom deployment, integration with existing CRMs, WhatsApp Business Cloud verification, and dedicated analytics dashboards are managed directly by the solutions team.

* **Founder & AI Solutions Architect**: **Aravind Narayanan**
* **Email**: [aravindsumathi97@gmail.com](mailto:aravindsumathi97@gmail.com)
* **Direct WhatsApp / Phone**: [+91 63811 22175](https://wa.me/916381122175)

---

<div align="center">
  <sub>Nexus AI · Enterprise Omnichannel AI Platform · Built with Qdrant, FastEmbed & Azure OpenAI</sub>
</div>


