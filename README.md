# OpenTarget — Agentic AI for Biomedical Research

An **agentic AI system** that combines the [Open Targets Platform](https://platform.opentargets.org/) GraphQL API with LLM-powered reasoning to answer complex questions about **diseases, drugs, and gene targets**.

The repository ships two complementary systems:

| Component | Description |
|-----------|-------------|
| **`open_targets_agentic_ai/`** | Multi-agent pipeline (Planner → Researcher → Reasoning → Response) backed by Groq LLM and Open Targets API |
| **`biochirp_code/`** | Docker-based biomedical QA service using TTD, CTD & HCDT databases with semantic search (Qdrant) |
| **`opentarget_functions/`** | Standalone function library for Open Targets API queries |

---

## Architecture

```
User Query
    │
    ▼
┌──────────────┐
│ Orchestrator │──── orchestrates 5 agents
└──────────────┘
    │
    ├─► PlannerAgent      → step-by-step research plan
    ├─► MemoryAgent       → retrieve similar past interactions
    ├─► ResearcherAgent   → gather evidence via domain tools
    │       ├── DiseaseTool  ─┐
    │       ├── DrugTool     ─┼──► Open Targets GraphQL API
    │       └── TargetTool   ─┘
    ├─► ReasoningAgent    → chain-of-thought analysis
    ├─► ResponseAgent     → generate final answer
    └─► ValidatorTool     → quality validation
```

Key design choices:

- **Graceful degradation** — works without an LLM via rule-based fallback agents.
- **Entity resolution** — maps free-text names to standard biomedical IDs (EFO, ChEMBL, Ensembl).
- **Memory-augmented** — learns from prior interactions to enrich future answers.
- **Evidence-tracked** — every finding carries a source and confidence score.

---

## Quick Start

### 1. Clone

```bash
git clone https://github.com/manvendra3110/OpenTarget.git
cd OpenTarget
```

### 2. Create virtual environment

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# Linux / macOS
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set environment variables

```bash
# Required only if you want LLM-powered agents (optional — rule-based fallback is available)
export GROQ_API_KEY="your_groq_api_key"
```

### 5. Run the CLI

```bash
cd open_targets_agentic_ai
python app.py
```

You will be prompted to enter a biomedical question. The system runs the full agentic pipeline and prints:

- **Final Answer** — evidence-based research summary
- **Validation Report** — quality and coverage assessment

---

## Project Structure

```
OpenTarget/
├── open_targets_agentic_ai/     # Main agentic AI system
│   ├── app.py                   # CLI entry point
│   ├── config.py                # Settings (LLM, API, feature flags)
│   ├── agents/                  # Planner, Researcher, Reasoning, Response, Memory
│   ├── core/                    # Orchestrator, LLM client, schemas, state
│   ├── opentarget/              # GraphQL client, resolvers, data modules
│   ├── tools/                   # Disease, Drug, Target, Validator tools
│   ├── notebooks/               # Jupyter experiments
│   └── data/                    # Runtime: cache, logs, memory (git-ignored)
│
├── biochirp_code/               # BioChirp QA system (Docker microservices)
│   └── biochirp/
│       ├── app/                 # Tool services (planner, semantic, fuzzy, …)
│       ├── config/              # Settings, schemas, guardrails
│       ├── database/            # TTD, CTD, HCDT data stores
│       ├── evaluation/          # Benchmarks (MCQ, SQL, MCP, robustness)
│       ├── frontend/            # Web UI
│       └── docker-compose.yml
│
├── opentarget_functions/        # Standalone Open Targets function library
│
├── *.ipynb                      # Top-level exploration notebooks
├── requirements.txt             # Root-level Python dependencies
├── pyproject.toml               # Project metadata
└── .gitignore
```

---

## Configuration

All settings live in [`open_targets_agentic_ai/config.py`](open_targets_agentic_ai/config.py):

| Variable | Default | Description |
|----------|---------|-------------|
| `GROQ_API_KEY` | `""` (env var) | Groq Cloud API key |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | LLM model name |
| `TEMPERATURE` | `0.2` | Generation temperature |
| `USE_LLM` | `True` | Set `False` for rule-based only |
| `USE_MEMORY` | `True` | Enable memory-augmented answers |
| `USE_VALIDATION` | `True` | Enable output validation |

---

## Domain Tools

| Tool | Capabilities |
|------|-------------|
| **DiseaseTool** | Drug & target associations, phenotypes, GWAS evidence, clinical phases |
| **DrugTool** | Indications, mechanisms of action, safety warnings, pharmacogenomics, adverse events |
| **TargetTool** | Associated diseases, pathways, expression, tractability, essentiality scores |

All tools query the **Open Targets Platform GraphQL API v4** via an async `httpx` client with retry logic and cursor-based pagination.

---

## BioChirp (Docker)

See [`biochirp_code/biochirp/README.md`](biochirp_code/biochirp/README.md) for the full Docker-based setup of the BioChirp QA system (TTD, CTD, HCDT databases + Qdrant semantic search).

```bash
cd biochirp_code/biochirp
cp .env.example .env   # fill in API keys
docker compose up --build -d
```

---

## Technologies

| Layer | Technology |
|-------|-----------|
| LLM | [Groq](https://groq.com/) (Llama-3.3-70b) with rule-based fallbacks |
| Data | [Open Targets Platform](https://platform.opentargets.org/) GraphQL API v4 |
| HTTP | httpx (async, retry, pagination) |
| Data processing | pandas |
| Deployment | Docker (BioChirp services) |
| Semantic search | Qdrant (BioChirp) |

---

## License

This project is provided for academic and research purposes.

---

## Author

[Manvendra Singh](https://github.com/manvendra3110)
