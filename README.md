# Agentic Fraud Detection System

An AI-powered fraud detection platform combining XGBoost ML classification with a LangGraph investigative agent. Transactions are scored in real-time and high-risk cases are routed to a multi-step AI investigator that gathers evidence, queries a fraud-pattern knowledge base, and issues structured verdicts.

---

## Architecture

```
Transaction
    │
    ▼
┌───────────────┐      ┌────────────────────────────────────────┐
│  XGBoost ML   │──────│            LangGraph Agent             │
│   Classifier  │      │  triage → history → merchant →         │
│  (fraud score)│      │  location → KB search → verdict →      │
│  + SHAP       │      │  action                                │
└───────────────┘      └────────────────────────────────────────┘
                                      │
                      ┌───────────────┼───────────────┐
                      ▼               ▼               ▼
                 PostgreSQL       ChromaDB          FastAPI
                 (history)   (fraud patterns)   REST + WebSocket
```

## Tech Stack

| Layer            | Technology                          |
|------------------|-------------------------------------|
| ML Classifier    | XGBoost 2.1 + SHAP explainability   |
| Investigative AI | LangGraph 0.4 + Gemini 2.0 Flash    |
| Knowledge Base   | ChromaDB 0.5 + sentence-transformers|
| API              | FastAPI 0.115 + Pydantic v2         |
| Database         | PostgreSQL 16 (asyncpg + SQLAlchemy)|
| Frontend         | React 18 + TypeScript + Tailwind    |
| Infrastructure   | Docker Compose                      |

---

## Quick Start

### Prerequisites
- Docker & Docker Compose
- (Optional) Gemini API key for live LLM verdicts

```bash
# 1. Clone and enter the project
cd e:/Projects/agentic-fraud-detection

# 2. Copy environment variables
cp .env.example .env
# Edit .env — set POSTGRES_PASSWORD and optionally GEMINI_API_KEY

# 3. Train the ML model (one-time, ~3 min)
docker compose run --rm backend python scripts/train_model.py

# 4. Seed the knowledge base (one-time, ~30 s)
docker compose run --rm backend python scripts/seed_kb.py

# 5. Start all services
docker compose up -d

# 6. Access the dashboard
open http://localhost:3000
# API docs: http://localhost:8000/docs
```

### Development (no Docker)

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt -r requirements-dev.txt

# Start PostgreSQL via Docker only
docker compose up postgres redis -d

# Train model
python scripts/train_model.py

# Seed knowledge base
python scripts/seed_kb.py

# Run API
uvicorn main:app --reload

# Frontend
cd ../frontend
npm install
npm run dev
```

---

## Running Tests

```bash
cd backend
pytest tests/ -v --cov=. --cov-report=term-missing
```

Expected results:
- `tests/test_ml_model.py` — 8 tests (precision ≥ 0.50, recall ≥ 0.40, AUC-ROC ≥ 0.85)
- `tests/test_tools.py` — 10 tests
- `tests/test_agent.py` — 8 tests
- `tests/test_knowledge_base.py` — 4 tests

> Tests use a 2,000-sample model for speed. Production training (100k samples) achieves precision ≥ 0.85, recall ≥ 0.80, AUC-ROC ≥ 0.95.

---

## API Reference

All endpoints are prefixed with `/api/v1`.

| Method | Path                           | Description                         |
|--------|--------------------------------|-------------------------------------|
| POST   | `/transaction/analyze`         | Analyse a single transaction        |
| POST   | `/transaction/batch`           | Batch analysis (max 100)            |
| GET    | `/transaction/{id}`            | Get transaction + investigation     |
| GET    | `/user/{id}/transactions`      | Paginated transaction history       |
| GET    | `/analytics/summary`           | Today's fraud metrics               |
| GET    | `/investigations/queue`        | Pending review queue                |
| PATCH  | `/investigation/{id}/resolve`  | Analyst resolution                  |
| GET    | `/health`                      | System health check                 |

Full OpenAPI docs: `http://localhost:8000/docs`

---

## Environment Variables

| Variable                | Default        | Required | Description                            |
|-------------------------|----------------|----------|----------------------------------------|
| `GEMINI_API_KEY`        | —              | No       | Enables live LLM verdicts              |
| `DATABASE_URL`          | see below      | Yes      | asyncpg connection string              |
| `POSTGRES_PASSWORD`     | `changeme`     | Yes      | PostgreSQL password                    |
| `REDIS_URL`             | —              | No       | Redis cache (optional)                 |
| `CHROMADB_PATH`         | `./chromadb_data` | No    | Persistent vector store path           |
| `ML_MODEL_PATH`         | `./ml/models/fraud_model.joblib` | No | Trained model path |
| `FRAUD_SCORE_THRESHOLD` | `0.5`          | No       | Minimum score to trigger investigation |
| `AUTO_BLOCK_THRESHOLD`  | `0.9`          | No       | Score that triggers auto-block         |
| `ENVIRONMENT`           | `development`  | No       | `development` / `production`           |

---

## Fraud Detection Logic

### ML Layer (XGBoost)
- Trained on 100,000 synthetic transactions with realistic fraud patterns
- Features: amount, merchant category, hour, velocity, location match, international flag
- SMOTE applied to handle class imbalance (~2% fraud rate)
- SHAP values provide per-transaction feature attribution

### Agent Layer (LangGraph)
- **Triage**: score < 0.5 → skip; 0.5–0.7 → MEDIUM; 0.7–0.9 → HIGH; ≥ 0.9 → CRITICAL
- **MEDIUM depth**: transaction history + merchant reputation only
- **HIGH/CRITICAL depth**: all tools (+ location analysis + KB pattern matching)
- **Verdict**: Gemini 2.0 Flash generates structured JSON with risk level, action, reasoning
- **Auto-block**: CRITICAL depth (score ≥ 0.9) bypasses analyst review

---

## Project Structure

```
agentic-fraud-detection/
├── backend/
│   ├── agent/           # LangGraph nodes, graph, prompts, state
│   ├── api/             # FastAPI routes and Pydantic schemas
│   ├── database/        # SQLAlchemy models, repository, migrations
│   ├── knowledge_base/  # ChromaDB builder, retriever, 50 fraud patterns
│   ├── ml/              # XGBoost model, trainer, evaluator, synthetic data
│   ├── tools/           # 4 investigation tools
│   ├── scripts/         # generate_data, train_model, seed_kb
│   └── tests/           # pytest test suite
├── frontend/
│   └── src/
│       ├── components/  # React UI components
│       ├── hooks/       # Data-fetching hooks
│       ├── services/    # API client
│       └── types/       # TypeScript types
├── docs/                # Architecture and operational guides
├── docker-compose.yml
└── .github/workflows/   # CI/CD pipelines
```

---

## Documentation

See the [docs/](docs/) directory for:
- [Architecture Guide](docs/ARCHITECTURE.md)
- [Installation Guide](docs/INSTALLATION.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Configuration Reference](docs/CONFIGURATION.md)
- [Deployment Guide](docs/DEPLOYMENT_GUIDE.md)
- [Security Guide](docs/SECURITY.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)

---

## License

MIT
