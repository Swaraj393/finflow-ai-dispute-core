# FinFlow Enterprise AI Dispute Core

An enterprise-grade, event-driven AI agent pipeline built to automate financial transaction disputes, assess risk profiles, and manage asynchronous Human-in-the-Loop authorization.

> ⚠️ **Project Context & Disclaimer** > **FinFlow** is a entirely **fictional company** created as a simulated sandbox environment. This repository does not handle live commercial capital, nor is it connected to a real financial institution. Instead, it serves as a high-fidelity production blueprint designed to demonstrate advanced AI engineering patterns, structural LLM extraction, multi-threaded state management via LangGraph, and resilient asynchronous web patterns using FastAPI and PostgreSQL.

---

## 🏗️ System Architecture

The core of this system handles incoming unstructured customer complaints and pipes them through an asynchronous state-machine graph. The workflow utilizes independent execution lanes isolated by tracking barcodes (`thread_id`), ensuring ACID-compliant transaction persistence.

[Raw Ticket Text]
          │
          ▼
┌───────────────────┐
│  1. Triage Node   │ ──► Structural Data Extraction via GPT-4o
└───────────────────┘
          │
          ▼
┌───────────────────┐
│   2. Audit Node   │ ──► Simulates External API Gateway Calls
└───────────────────┘
          │
          ▼
┌───────────────────┐
│ 3. Risk Eval Node │ ──► Reads Long-Term Memory (PostgresStore)
└───────────────────┘
     /    │    \
    /     │     \  (Conditional Routing)
   /      │      \
  ▼       ▼       ▼
┌─────────┐ ┌───────┐ ┌────────────────────┐
│ Auto-   │ │ Auto- │ │ 4. Human Review    │
│ Approve │ │ Deny  │ │    (STATE PAUSED)  │
└─────────┘ └───────┘ └────────────────────┘
│          │         │ (Postgres Checkpointed)
│          │         ▼
│          │     ┌────────────────────┐
│          │     │  5. Process HITL   │ ──► Receives Manual Override
│          │     └────────────────────┘
\          │         /
\         │        /
▼        ▼       ▼
┌───────────────────┐
│ 6. Memory Update  │ ──► Writes Repeat Offenders to Long-Term Memory
└───────────────────┘
│
▼
[  END  ]


---

## 🛠️ Tech Stack & Core Libraries

* **Orchestration & State Memory:** `LangGraph` & `LangChain`
* **Web Framework:** `FastAPI` (Asynchronous ASGI Engine via `Uvicorn`)
* **Persistence Layer:** `PostgreSQL` (Managed connection pooling via `psycopg_pool`)
* **Underlying Model:** OpenAI `gpt-4o` (Deterministic Structured Output configuration)
* **Data Guardrails:** `Pydantic v2`

---

## 📂 Repository Structure

```text
├── main.py                  # FastAPI Application Server (Asynchronous Endpoints)
├── src/
│   ├── __init__.py          # Root package marker
│   ├── graph/
│   │   ├── __init__.py      # Package routing desk
│   │   ├── nodes.py         # Computational workers & execution steps
│   │   ├── edges.py         # Routing conditional logic ("Traffic Cop")
│   │   ├── state.py         # Structured schemas for runtime memory boxes
│   │   └── workflow.py      # Assembly factory compiling the state graph
│   └── tools/
│       ├── __init__.py      
│       └── database.py      # Mock external REST/Database data infrastructure
├── .env.example             # Template for security credentials
└── .gitignore               # Strict exclusion matrix protecting secret files