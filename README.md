# 🏢 Enterprise On-Prem Agentic AI Platform

A fully on-premise, multi-tenant, air-gapped agentic AI platform designed for enterprise scale. Built using **FastAPI**, **LangGraph**, **Qdrant**, **Redis**, **PostgreSQL**, and a **Next.js** web frontend.

---

## 🏗 System Architecture & AI Pipeline

The platform is designed around a multi-tier decoupled microservices architecture, enforcing tenant isolation, strict security, and modularity at every layer.

```mermaid
graph TD
    %% User Channels
    subgraph 1. User Interaction Layer
        A1[WhatsApp / Web / Voice]
    end

    %% Gateway
    subgraph 2. API Gateway
        B1[NGINX Reverse Proxy & Load Balancer]
        B1 -->|TLS Termination & Rate Limiting| B2[Communication Service Layer]
    end
    
    A1 --> B1

    %% Communication
    subgraph 3. Communication & Session Management
        B2 -->|Webhooks / WebSockets| C1[Session Manager]
        C1 <-->|Read/Write State| C2[(Redis ST Session Cache)]
    end

    %% Central Orchestration (LangGraph)
    subgraph 4. Central Orchestrator Agent
        C1 -->|Normalized Payload| D1[LangGraph FSM Router]
        
        D1 --> D2{Intent Classification LLM}
        
        D2 -->|HR Policy / Leaves| D3[HR Agent Router]
        D2 -->|IT Support / Tickets| D4[IT Agent Router]
        D2 -->|General Queries| D5[General RAG Router]
        
        D1 <-->|Context Loading| M1[(PostgreSQL Long-Term Memory)]
    end

    %% Specialized Agents
    subgraph 5. Tenant Agent Execution Cells
        D3 --> E1[HR Tool Executor]
        D4 --> E2[IT Tool Executor]
        D5 --> E3[Knowledge Retrieval Executor]
        
        E1 <-->|Leave Balances / Approvals| T1[(Enterprise HR DB)]
        E2 <-->|ServiceNow / Jira API| T2[(Enterprise IT Service Desk)]
        E3 <-->|Semantic Search| T3[(Qdrant Vector DB)]
    end

    %% LLM Backend
    subgraph 6. Inference Infrastructure
        D2 -.-> LLM[Ollama / vLLM Inference Server]
        E1 -.-> LLM
        E2 -.-> LLM
        E3 -.-> LLM
    end

    %% Response Flow
    E1 --> R1[Response Generator]
    E2 --> R1
    E3 --> R1
    R1 -->|Persist Audit| M1
    R1 -->|Send Reply| B2
```

---

## 🛡 12 Core Architectural Layers

1. **User Interaction Layer**: Handles WhatsApp Business webhook payloads, WebSocket streaming connections, and mobile/web interaction clients.
2. **API Gateway Layer (NGINX)**: Acts as the single entry point. Provides TLS termination, path routing, and strict rate-limiting policies to prevent denial-of-service.
3. **Communication Service Layer**: Translates external payloads into normalized internal request formats and manages session mappings.
4. **Central Orchestrator Agent (LangGraph)**: The control hub. Uses a deterministic finite-state machine (FSM) compiled in LangGraph to manage intent classification, load context, retrieve knowledge, execute routing, and update memory.
5. **Tenant Agent Clusters**: Specialized execution cells. Each tenant can deploy isolated instances of specialized agents (HR, IT Support, General KB) with custom system prompts.
6. **Knowledge Infrastructure (RAG)**: Integrates document loaders (PDF, CSV, plain text), recursive chunking strategies, local sentence-transformer models, and Qdrant collections to serve vector context.
7. **Memory Architecture**:
   - **Short-Term (Redis)**: Sliding context window of the last *N* turns per session.
   - **Long-Term (PostgreSQL)**: Permanent storage of user profiles, preferences, and chat history summaries.
   - **Semantic (Qdrant)**: Embeds user preferences and actions to enable episodic retrieval.
8. **Tool Execution Layer**: Connects agent decisions with real-world enterprise databases/APIs (e.g., ticket creation, leave logging).
9. **LLM Inference Infrastructure**: Serves open-weights models (Llama 3, Qwen, DeepSeek) completely on-premise using Ollama (development) or vLLM (production GPU serving).
10. **Security Layer**: Ensures zero-trust internal microservices communication using JWTs and headers auth, tenant isolation using distinct namespace databases, and prompt-injection sanitization.
11. **Monitoring & Observability**: Scrapes service performance metrics via Prometheus and displays them inside Grafana dashboards.
12. **Deployment Infrastructure**: Ready for containerized setups with Docker Compose and production orchestration with Kubernetes manifest definitions.

---

## 🔄 End-to-End Execution Pipeline

When an employee asks: *"I want to apply for a sick leave starting next Monday"*

1. **Gateway Ingestion**: NGINX receives the request, runs rate-limiting checks, and passes it to the Communication Layer.
2. **Session Identification**: The Communication service queries Redis to resolve the user ID to a stable `session_id`.
3. **Orchestrator Node - Context Loading**: The LangGraph orchestrator triggers, loading short-term conversational context from Redis and long-term user preferences (like department and manager) from PostgreSQL.
4. **Orchestrator Node - Intent Classification**: The LLM evaluates the prompt and classifies the intent as `hr_policy` with a high confidence score, moving the LangGraph state machine to the HR node.
5. **Knowledge Retrieval**: The RAG pipeline performs a semantic search on Qdrant, retrieving the company's specific sick leave policy chunks.
6. **Tool Resolution & Execution**: The `HR Agent` executes the `hr_manage_leaves` tool to check existing balances, validates the availability of leave, and executes a mock database entry.
7. **Memory Persistence**: The orchestrator updates the Redis history window, logs an audit record to PostgreSQL, and formulates the response: *"Your 1-day sick leave starting on [date] is approved."*
8. **Egress**: The payload is sent back through the WebSocket/Webhook layer to the user.

---

## 🚀 Setup & Execution Guide

### Prerequisites
- **Python**: version 3.9+ or higher.
- **Docker**: with Docker Compose installed.

### Step 1: Run Workspace Setup
Initialize directories, volume locations, and create the local environment file:

```bash
chmod +x scripts/setup.sh
./scripts/setup.sh
```

### Step 2: Configure Environment Variables
Open the generated `.env` file and set your credentials. By default, the stack is configured to run on-premise using local services:

```env
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://ollama:11434
OLLAMA_MODEL=llama3
```

### Step 3: Run with Docker Compose
To spin up all microservices and databases (NGINX, Redis, Postgres, Qdrant, Ollama, and the Python services):

```bash
docker-compose up --build -d
```

Verify that all services are online:
```bash
docker-compose ps
```

### Step 4: Bootstrapping Vector Knowledge Base
To ingest company policies (HR handbook, IT troubleshooting guide) into the Qdrant database:

```bash
# Set up a local environment for scripts
python3 -m venv .venv
source .venv/bin/activate
pip install -r services/knowledge/requirements.txt

# Run the ingestion script
python scripts/ingest_sample_docs.py
```

### Step 5: Start the Frontend UI
Build and run the Next.js development server to view the chat interface and admin dashboard:

```bash
cd frontend
npm install
npm run dev
```

- **Chat Interface**: Open [http://localhost:3000](http://localhost:3000)
- **Admin Ingestion Portal**: Open [http://localhost:3000/admin](http://localhost:3000/admin) to upload PDFs, CSVs, or text files directly into the RAG database.

### Step 6: Deploying on Kubernetes (Production)
For orchestrating across an enterprise cluster, deploy using the all-in-one manifest:

```bash
kubectl apply -f infra/kubernetes/all_in_one.yaml
```

This deploys:
- Namespace `agent-platform`
- StatefulSets for Qdrant, Postgres, and Redis
- Replicated Deployments for the Python microservices
- NodePort access for NGINX Gateway on port `30080`

---

## 🧪 Running Verification Tests

Unit and integration tests are powered by `pytest`. Run them inside your virtual environment to verify system wiring:

```bash
# Ensure dependencies are installed
pip install pytest pytest-asyncio fastapi pydantic httpx uvicorn langgraph langchain-core qdrant-client redis asyncpg

# Run test suite
PYTHONPATH=. pytest
```
