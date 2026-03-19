# HelmAI

**Enterprise AI Governance and Runtime Control Platform**

HelmAI is an enterprise-grade governance infrastructure platform that provides centralized control, policy enforcement, and risk visibility across all AI systems operating within an organization.

## Architecture

| Plane | Services | Purpose |
|-------|----------|---------|
| **Data Plane** | Enforcement Engine | Runtime interception, verdict generation (p95 <250ms) |
| **Control Plane** | Gateway, AI Registry, Policy, Risk, Incident, Alert | Config, orchestration, monitoring |
| **Client** | Governance Dashboard | Enterprise visibility & management |

## Tech Stack

- **Backend:** Python 3.11+ / FastAPI / Uvicorn
- **Frontend:** React 18 / Vite / TypeScript / Tailwind CSS
- **Data:** Firestore / BigQuery / Redis
- **AI:** Vertex AI (Gemini)
- **Events:** Google Pub/Sub
- **Infra:** Docker / Cloud Run / Terraform

## Quick Start

```bash
# Install Python dependencies
pip install -e ".[dev]"

# Start all services locally
docker-compose up --build

# Or run individual service
cd services/gateway && uvicorn app.main:app --reload --port 8000
```

## Project Structure

```
services/           Backend microservices (Python/FastAPI)
shared/             Shared schemas, utils, middleware
dashboard/          React governance dashboard
infrastructure/     Docker, Terraform, scripts
tests/              Unit, integration, load tests
docs/               Architecture, API specs, runbooks
```

## License

Proprietary — All rights reserved.
