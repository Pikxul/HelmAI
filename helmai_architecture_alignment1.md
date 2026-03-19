# HelmAI — Architecture, Features, Workflow & Alignment Evaluation

> Enterprise AI Governance and Runtime Control Platform

---

## 0. Core Design Principles

> **Gemini provides contextual policy reasoning, while the enforcement engine applies deterministic governance decisions.**

This distinction is foundational. HelmAI is not an LLM system — it is a **governance infrastructure layer** that uses LLMs as one reasoning input among many, never as the final authority.

| Principle | Implementation |
|-----------|---------------|
| Deterministic decisions | `EnforcementEvaluator._select_strictest_action()` owns the verdict — Gemini cannot override it |
| LLM as reasoning advisor | Gemini returns `{violated: bool, confidence: float, explanation: str}` — treated as evidence, not command |
| Compile-time LLM, not per-request | Gemini runs once when a policy is saved; per-request evaluation is deterministic |
| Audit immutability | SHA-256 hash-chained audit entries ([crypto.py](file:///c:/Users/Mrityunjoy/HelmAI/shared/utils/crypto.py)) — any tamper is detectable |

---

## 1. System Architecture

### Control Plane vs Data Plane

HelmAI follows a **control plane / data plane** architecture pattern — the same model used by Google Cloud, Istio, and enterprise security platforms.

| Plane | Components | Purpose |
|-------|-----------|--------|
| **Control Plane** | Dashboard · Policy Service · AI Registry · Risk Engine | Policy authoring, system registration, governance configuration, visibility |
| **Data Plane** | Enforcement Engine · API Gateway interception | Per-request runtime enforcement — the hot path that intercepts AI outputs |

Control plane changes propagate to the data plane via **Redis policy cache** (TTL 300s). The data plane never needs a restart to enforce new policies.

---

### High-Level Platform Architecture

```mermaid
graph TB
    subgraph Users["👤 End Users / Enterprise Apps"]
        U1[LLM App User]
        U2[Compliance Team]
        U3[AI Engineer]
    end

    subgraph Dashboard["🖥️ HelmAI Dashboard (React + TypeScript + Vite)"]
        D1[Control Tower]
        D2[Policy Manager]
        D3[Risk Analytics]
        D4[AI Registry]
        D5[Enforcement Explorer]
        D6[Incident Log]
    end

    subgraph Gateway["🛡️ API Gateway (FastAPI · Cloud Run)"]
        GW[Gateway Service :8000]
        AUTH[JWT Auth + RBAC]
        PROXY[Authenticated Proxy]
        SEC[Security Headers Middleware]
        OBS[Observability Middleware]
    end

    subgraph ControlTower["🗼 Enterprise AI Control Tower"]
        REG[AI Registry :8001]
        INC[Incident Service :8005]
        ALERT[Alert Orchestration :8006]
        RISK[Risk Engine :8004]
    end

    subgraph ConstitutionEngine["⚙️ Adaptive Constitution Engine"]
        POL[Policy Service :8002]
        COMP[Policy Compiler]
        ENF[Enforcement Engine :8003]
        EVAL[Enforcement Evaluator]
    end

    subgraph GoogleCloud["☁️ Google Cloud Platform"]
        VERTEX[Vertex AI · Gemini 1.5 Pro/Flash]
        FS[Firestore]
        BQ[BigQuery Audit Logs]
        PS[Pub/Sub Events]
        REDIS[Redis Cache]
    end

    subgraph Shared["📦 Shared Library (Python Package)"]
        SCONF[Config · Settings]
        SAUTH[Auth Middleware · JWT]
        SSCHEMA[Pydantic Schemas]
        SCRYPTO[Crypto · Audit Chain]
        SPII[PII Sanitizer]
        SLOG[Structured Logger]
        SERR[Error Hierarchy]
    end

    U1 -->|AI output| Gateway
    U2 -->|Policy authoring| Dashboard
    U3 -->|System registration| Dashboard
    Dashboard --> Gateway

    Gateway --> AUTH
    Gateway --> PROXY
    PROXY --> ControlTower
    PROXY --> ConstitutionEngine

    POL --> COMP
    COMP -->|compile-time only| VERTEX
    ENF --> EVAL
    EVAL -->|contextual rules| VERTEX
    EVAL -->|fast path| EVAL

    ControlTower --> GoogleCloud
    ConstitutionEngine --> GoogleCloud
    EVAL --> REDIS
    POL --> REDIS

    Shared -.->|imported by| Gateway
    Shared -.->|imported by| ControlTower
    Shared -.->|imported by| ConstitutionEngine
```

---

### Enforcement Latency Targets (SLO)

| Path | Target (p95) | Mechanism |
|------|-------------|----------|
| Deterministic enforcement | **< 250ms** | Regex, keyword match, threshold — no LLM |
| Contextual enforcement | **< 900ms** | Gemini via Vertex AI (`gemini-1.5-flash`) with 700ms timeout |
| Policy propagation | **< 5s** | Redis TTL-based cache invalidation |

If the contextual path exceeds the SLO or Gemini is unavailable, the enforcement engine enters **DEGRADED mode** — escalating rather than blocking to preserve availability.

---

### Service Layer Detail

```mermaid
graph LR
    subgraph "Enforcement Pipeline (per request)"
        A[AI Output] --> B[Enforcement Engine]
        B --> C{Filter by Scope}
        C --> D[Deterministic Rules]
        C --> E[Contextual Rules]
        D -->|regex/keywords/threshold| F[Violations]
        E -->|Gemini via Vertex AI| F
        F --> G{Select Strictest Action}
        G -->|ALLOW| H1[Pass Through]
        G -->|MODIFY| H2[Redact & Return]
        G -->|BLOCK| H3[Block + Log]
        G -->|ESCALATE| H4[Alert + Log]
    end

    subgraph "Policy Compilation Pipeline (one-time)"
        P1[Natural Language Policy] --> P2[Policy Service]
        P2 --> P3[Policy Compiler]
        P3 -->|SEMANTIC rules| P4[Gemini · Vertex AI]
        P3 -->|CONTAINS/MATCHES| P5[Deterministic Compile]
        P4 --> P6[CompiledRule]
        P5 --> P6
        P6 --> P7[(Redis Cache)]
    end
```

---

### Policy Compilation Pipeline

Policies travel through a **three-stage compilation pipeline** before reaching the data plane:

```
Natural Language Policy
  "AI must not provide financial crime assistance."
          │
          ▼
  Structured Policy Rule DSL
  { operator: SEMANTIC_MATCH, field: output.content, contextual: true }
          │
          ▼ (Gemini via Vertex AI — compile time only)
  Compiled Evaluation Graph
  { keywords: [...], regex_patterns: [...], requires_llm: false }
          │
          ▼ (stored in Redis policy cache)
  Enforcement Engine reads pre-compiled rules — no LLM per request
```

This design means LLM intelligence pays a **one-time compile cost**, not a per-request cost. The output is a deterministic, auditable rule tree.

---

## 2. Feature Map

### Enterprise AI Control Tower

| Feature | Service | Status | Storage |
|---------|---------|--------|---------|
| AI System Inventory | `ai-registry` | ✅ Seeded | In-memory → Firestore |
| Risk Classification | `risk-engine` | ✅ Computed | In-memory → BigQuery |
| 8-Factor Risk Scoring | `risk-engine/scorer.py` | ✅ Weighted model | In-memory |
| Repeat Violation Penalty | `risk-engine/scorer.py` | ✅ Multiplier applied | In-memory |
| Risk Trend Detection | `risk-engine/scorer.py` | ✅ RISING/STABLE/FALLING | In-memory |
| Incident Logging | `incident-service` | ✅ CRUD | In-memory → Firestore |
| Immutable Audit Chain | [shared/utils/crypto.py](file:///c:/Users/Mrityunjoy/HelmAI/shared/utils/crypto.py) | ✅ SHA-256 hash chain | Not wired to BQ yet |
| Alert Orchestration | `alert-orchestration` | ✅ Routes | Not wired to Pub/Sub |
| Governance Dashboard | `dashboard/` | ✅ UI built | **Mock data only** |

### Adaptive Constitution Engine

| Feature | Service | Status | Notes |
|---------|---------|--------|-------|
| Natural Language Policy Authoring | `policy-service` | ✅ Schema + API | NL → rules not LLM-wired |
| Policy CRUD + Versioning | `policy-service` | ✅ Full CRUD | In-memory |
| Policy Activation / Suspension | `policy-service` | ✅ Toggle endpoint | In-memory |
| Policy Compilation | `policy-service/compiler.py` | ✅ Deterministic | Gemini call is stub |
| Rule Scope Filtering | `enforcement-engine/evaluator.py` | ✅ dept/geo/system | Working |
| Deterministic Evaluation | `enforcement-engine/evaluator.py` | ✅ regex/kw/threshold | Working |
| Contextual (LLM) Evaluation | `enforcement-engine/evaluator.py` | ⚠️ Stub | Keyword-proximity only |
| ALLOW / MODIFY / BLOCK / ESCALATE | `enforcement-engine/evaluator.py` | ✅ All actions | Working |
| Output Modification (redaction) | `enforcement-engine/evaluator.py` | ✅ regex substitution | Working |
| Enforcement Mode (BALANCED/OBSERVE) | `enforcement-engine/evaluator.py` | ✅ Mode-aware | Working |
| Degraded Mode (LLM unavailable) | `enforcement-engine/evaluator.py` | ✅ ESCALATE fallback | Working |
| Policy Caching | [shared/config.py](file:///c:/Users/Mrityunjoy/HelmAI/shared/config.py) | ✅ Config defined | Redis not wired |

### Security & Governance Layer

HelmAI implements a **layered security governance model**:

| Layer | Feature | File | Status |
|-------|---------|------|--------|
| Authentication | JWT tokens (HS256, 30min expiry) | [shared/middleware/auth.py](file:///c:/Users/Mrityunjoy/HelmAI/shared/middleware/auth.py) | ✅ |
| Authorization | RBAC — Admin / Policy Manager / Auditor / Viewer | [shared/middleware/auth.py](file:///c:/Users/Mrityunjoy/HelmAI/shared/middleware/auth.py) | ✅ |
| Role-based policy editing | Only `SUPER_ADMIN`/`POLICY_MANAGER` can create/activate policies | `policy-service/routes` | ✅ |
| Audit immutability | SHA-256 hash-chained entries — tamper is mathematically detectable | [shared/utils/crypto.py](file:///c:/Users/Mrityunjoy/HelmAI/shared/utils/crypto.py) | ✅ |
| Compliance logging | Structured JSON logs with correlation ID + PII redaction | [shared/utils/logger.py](file:///c:/Users/Mrityunjoy/HelmAI/shared/utils/logger.py) | ✅ |
| PII redaction in logs | SSN, CC, email, phone scrubbed before any log output | [shared/utils/data_sanitizer.py](file:///c:/Users/Mrityunjoy/HelmAI/shared/utils/data_sanitizer.py) | ✅ |
| Transport security | HSTS, CSP, X-Frame-Options, X-Content-Type-Options | [shared/middleware/security_headers.py](file:///c:/Users/Mrityunjoy/HelmAI/shared/middleware/security_headers.py) | ✅ |
| Cache-control on auth | Auth + enforcement endpoints: `no-store, no-cache` | [shared/middleware/security_headers.py](file:///c:/Users/Mrityunjoy/HelmAI/shared/middleware/security_headers.py) | ✅ |
| Secret hardening | [validate_secrets()](file:///c:/Users/Mrityunjoy/HelmAI/shared/config.py#76-91) called at startup — warns on weak JWT keys | [shared/config.py](file:///c:/Users/Mrityunjoy/HelmAI/shared/config.py) | ✅ (BUG-006 fixed) |
| Rate limiting | Config defined (100 req / 60s window) | [shared/config.py](file:///c:/Users/Mrityunjoy/HelmAI/shared/config.py) | ⚠️ Redis not wired |

---

## 3. Runtime Enforcement Workflow

```mermaid
sequenceDiagram
    actor User
    participant AISys as Enterprise AI System
    participant ENF as HelmAI Enforcement Engine
    participant CACHE as Redis (CompiledRules)
    participant GEMINI as Gemini via Vertex AI
    participant BQ as BigQuery Audit Log
    participant INC as Incident Service
    participant ALERT as Alert Orchestration

    User->>AISys: Request
    AISys->>AISys: Generate AI output
    AISys->>ENF: POST /enforce {output, context}

    ENF->>CACHE: GET compiled_rules[ai_system_id]
    CACHE-->>ENF: List[CompiledRule]

    ENF->>ENF: Filter rules by scope (dept/geo/system)
    ENF->>ENF: Split → Deterministic + Contextual

    Note over ENF: FAST PATH (p95 < 250ms)
    ENF->>ENF: Evaluate CONTAINS / MATCHES / THRESHOLD rules

    alt Contextual rules exist
        Note over ENF,GEMINI: SLOW PATH (p95 < 900ms)
        ENF->>GEMINI: "Does this output violate {policy rule}?"
        GEMINI-->>ENF: {violated: bool, confidence: float, explanation: str}
    end

    ENF->>ENF: Select strictest action across all violations
    ENF->>ENF: Apply enforcement mode (BALANCED/OBSERVE/STRICT)

    alt Action = MODIFY
        ENF->>ENF: Apply regex redaction template
    end

    ENF-->>AISys: EnforcementVerdict {action, modified_output, violations}

    par Async post-enforcement
        ENF->>BQ: Stream enforcement event (audit)
        ENF->>INC: Create incident if BLOCK/ESCALATE
        INC->>ALERT: Trigger alert (Pub/Sub)
        ENF->>ENF: Update risk score for ai_system_id
    end

    AISys-->>User: Governed response (or block message)
```

---

## 4. Policy Compilation Workflow

```mermaid
flowchart TD
    A["Compliance team writes:\n'AI must not provide financial crime assistance.'"] 
    --> B[POST /policies]
    B --> C[Policy Service validates schema]
    C --> D{Rule operator type?}
    
    D -->|CONTAINS / MATCHES / THRESHOLD| E[Deterministic compile\nkeywords / regex / threshold pre-parsed]
    D -->|SEMANTIC_MATCH / contextual=true| F[Call Gemini via Vertex AI\nat compile time only]
    
    F --> G["Gemini returns:\n{keywords: [...], regex_patterns: [...]}"]
    G --> H[CompiledCondition with requires_llm=False\nnow deterministic]
    E --> H
    
    H --> I[Store CompiledRule in Redis\nTTL = 300s]
    I --> J[Enforcement Engine reads cache\nper-request — no LLM needed]
    
    style F fill:#4285f4,color:#fff
    style G fill:#4285f4,color:#fff
```

**Key design principle:** Gemini runs **once at compile time**. Per-request evaluation is deterministic. This achieves the SLO targets (p95 < 250ms deterministic, < 900ms contextual).

---

## 5. Vertex AI Alignment Scorecard

### Vision vs. Code Alignment

| Vision Requirement | Codebase Status | Score |
|---|---|:---:|
| Gemini via Vertex AI (not standalone API) | Config declares `VERTEX_AI_MODEL="gemini-1.5-pro"`, SDK in [pyproject.toml](file:///c:/Users/Mrityunjoy/HelmAI/pyproject.toml) — **calls not wired** | 🟡 60% |
| Policy Interpretation (NL → rules) | [PolicyCompiler](file:///c:/Users/Mrityunjoy/HelmAI/services/policy-service/app/compiler.py#27-100) compiles structure; **Gemini call is a stub** | 🟡 50% |
| Contextual Evaluation | [_evaluate_contextual()](file:///c:/Users/Mrityunjoy/HelmAI/services/enforcement-engine/app/evaluator.py#214-249) uses keyword-proximity; **Gemini call is a stub** | 🟡 40% |
| Violation Explanation | Explanation field exists in [Violation](file:///c:/Users/Mrityunjoy/HelmAI/shared/schemas/enforcement.py#61-72) schema; Gemini-generated text not used | 🟡 50% |
| Deterministic fast path | ✅ Fully implemented (regex, keywords, threshold) | 🟢 100% |
| Gemini makes reasoning, engine decides | ✅ Architecture enforces this — evaluator owns final action | 🟢 100% |
| Hybrid enforcement (deterministic + LLM) | ✅ Pipeline split implemented; LLM side is stub | 🟡 70% |
| Enterprise Auth (IAM/JWT/RBAC) | ✅ JWT + 4-role RBAC fully working | 🟢 100% |
| Audit Logging (immutable chain) | ✅ Crypto audit chain implemented; BQ not wired | 🟡 70% |
| Risk Scoring Engine | ✅ 8-factor weighted model + trend + multiplier | 🟢 95% |
| Incident Management | ✅ CRUD + schema; Pub/Sub not wired | 🟡 70% |
| Alert Orchestration | ✅ Routes exist; Pub/Sub not wired | 🟡 60% |
| AI Registry | ✅ Full CRUD + seed data | 🟢 90% |
| Firestore persistence | Config declared; **not wired** (in-memory dicts) | 🔴 20% |
| BigQuery audit trail | Config declared; **not wired** | 🔴 20% |
| Pub/Sub event streaming | Config declared; **not wired** | 🔴 20% |
| Redis policy cache | Config declared; **not wired** | 🔴 25% |
| Dashboard connected to APIs | **All mock data** | 🔴 10% |
| PII protection before Gemini prompts | [sanitize_pii()](file:///c:/Users/Mrityunjoy/HelmAI/shared/utils/data_sanitizer.py#48-65) exists; not gated before Gemini | 🟡 50% |

### Overall Alignment: **~62%** — Strong Foundation, Cloud Layer Unimplemented

---

## 6. Gap Analysis

### 🔴 Critical Gaps (Block production use)

| Gap | Impact | Fix |
|-----|--------|-----|
| Gemini not called in [_evaluate_contextual()](file:///c:/Users/Mrityunjoy/HelmAI/services/enforcement-engine/app/evaluator.py#214-249) | Contextual enforcement is keyword-proximity only — misses semantic violations | Wire `GenerativeModel.generate_content_async()` with `temperature=0.0` |
| Gemini not called in [PolicyCompiler](file:///c:/Users/Mrityunjoy/HelmAI/services/policy-service/app/compiler.py#27-100) | NL → rule compilation is purely structural | Add `_expand_semantic_condition()` using Vertex AI at compile time |
| Firestore not wired | All policies, systems, incidents lost on restart | Replace in-memory dicts with Firestore collections |
| BigQuery not wired | No immutable audit trail despite crypto chain existing | Add BigQuery streaming insert after each enforcement verdict |
| Dashboard on mock data | No live governance visibility | Wire `@tanstack/react-query` hooks to Gateway API |

### 🟡 Medium Gaps (Important for completeness)

| Gap | Fix |
|-----|-----|
| Pub/Sub not publishing | Add publish after incident creation and verdict emission |
| Redis not wired for caching | Wire `redis.asyncio` client for compiled rule cache |
| [sanitize_pii()](file:///c:/Users/Mrityunjoy/HelmAI/shared/utils/data_sanitizer.py#48-65) not gated before Gemini | Wrap all `generate_content()` calls with [sanitize_pii(content)](file:///c:/Users/Mrityunjoy/HelmAI/shared/utils/data_sanitizer.py#48-65) |
| Rate limiting config not enforced | Wire Redis-backed rate limit middleware |
| Secrets in env vars | Migrate to Secret Manager (Phase 4) |

### 🟢 Well-Implemented (Keep as-is)

- ✅ Deterministic enforcement pipeline (full, tested, correct)
- ✅ Hybrid enforcement split (deterministic → contextual) — architecture is right, LLM just needs wiring
- ✅ RBAC + JWT + security headers — fully functional
- ✅ PII sanitizer for log output — all 7 data safety tests pass  
- ✅ SHA-256 audit chain with tamper detection
- ✅ 8-factor risk scorer with trend + multiplier
- ✅ Enforcement modes (BALANCED / OBSERVE / STRICT with DEGRADED fallback)
- ✅ Policy scope filtering by AI system / department / geography

---

## 7. Recommended Priority Order

```mermaid
gantt
    title HelmAI Implementation Roadmap
    dateFormat  YYYY-MM-DD
    section Phase 1 · Gemini Wiring
    Wire Gemini into _evaluate_contextual()     :p1a, 2026-03-09, 3d
    Wire Gemini into PolicyCompiler             :p1b, after p1a, 3d
    Add PII gate before all Gemini calls        :p1c, 2026-03-09, 1d

    section Phase 2 · Persistence
    Wire Firestore for policies + registry      :p2a, after p1b, 5d
    Wire BigQuery for enforcement verdicts      :p2b, after p2a, 3d
    Wire Redis for compiled rule cache          :p2c, after p2a, 2d

    section Phase 3 · Events + Dashboard
    Wire Pub/Sub for incidents + alerts         :p3a, after p2b, 3d
    Connect dashboard to real API endpoints     :p3b, after p3a, 5d
    Replace mock data with react-query hooks    :p3c, after p3b, 3d

    section Phase 4 · Hardening
    Secret Manager migration                    :p4a, after p3c, 2d
    Workload Identity + VPC-SC                  :p4b, after p4a, 3d
    Vertex AI Model Monitoring for drift        :p4c, after p4b, 3d
```

---

## 8. Architecture Principle Alignment

The vision document states:

> **"HelmAI must not let Gemini make final decisions. Gemini provides reasoning. The enforcement engine makes the final deterministic decision."**

✅ **This principle is correctly implemented in the code.** The `EnforcementEvaluator._select_strictest_action()` method owns the final verdict. Gemini's output (confidence + violated flag) is treated as *evidence*, not a command. The `ACTION_PRIORITY` dict and enforcement mode logic are what determine the final action — Gemini cannot override them.

This is a strong and correct governance design. It makes HelmAI auditable, predictable, and compliant — which keyword/embedding-only systems cannot be.
