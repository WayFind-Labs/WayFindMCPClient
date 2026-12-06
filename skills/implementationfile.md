# Wayfind — Master Implementation Plan

The single-container public Next.js server now has `GET /health` returning
HTTP 200 `ok`, and `render-single.yaml` uses it for liveness. Advance
registration asks users to correct ages above 18 before confirmation; the
draft stays open and no MCP submission occurs for that invalid age.

## Isolated face embedding experiment

`biometrics/` contains a versioned, checksum-pinned YuNet/SFace embedding
service with private-key authorization. It is not deployed or connected to
case search. Adult sample and blank-image tests validate technical operation,
not child identity accuracy. Vector storage, deletion and candidate retrieval
are now implemented privately in the gateway. A model-to-storage worker and
durable queue exist and passed a synthetic adult-sample R2/Neon rehearsal; they
are not deployed. Child-specific
evaluation remains open in the canonical plan.

## Private media foundation, disabled (3 December 2026)

The pinned gateway has migration 003, a report-bound raw image upload route,
metadata stripping, AES-GCM encryption, and S3-compatible ciphertext storage.
The pinned frontend has optional acknowledged face, left-hand, and right-hand
photo slots with camera framing guides and a file picker fallback. The gateway
enforces one active image per slot in migration 011 and restores slot status
through a session-bound GET. A synthetic three-photo browser upload and refresh
passed against private R2 and Neon, then test data was removed. Public deployment
flags remain off. Render secrets, provider backup expiry, old-key retirement,
and live camera capture on a device remain.
Both Docker web builds accept a default-off private-media UI build argument.
The single-container launcher requires media secrets when image mode is on and
passes them only to the gateway. The single- and four-service Render templates
keep image and matching flags off by default.
A key ring
supports active-key rotation with old-key readback. Found/missing closure
and registration withdrawal purge linked encrypted objects. No matching is active.

## Current post-prototype execution plan (2 December 2026)

See [`docs/POST_MVP_IMPLEMENTATION_PLAN.md`](../docs/POST_MVP_IMPLEMENTATION_PLAN.md)
for the current checked implementation order: durable missing-child report and
advance-registration journeys, then biometric foundation, initial matching,
matching improvement, review and added capabilities, and public launch.
Historical phase labels below include disabled stubs and do not mark those
journeys as ready. The gateway now has private report-only contracts, tables,
and internal routes; the public report-only cards are enabled in Docker and
Render builds after agent, frontend, and full-stack verification.
Typed agent/MCP clients now call both internal routes and reject missing
receipts; see the current plan for later phases. Dense replies get one focused
Groq recheck for required facts missed by the first extraction.
Distinct report-only prompts and draft state exist behind
`ENABLE_REPORT_ONLY_INTAKES`, default off locally and on in deployment configs.
Report-only safety interruptions are routed through the new structured
extractor and answered without discarding the draft.

## One-service Render demo option

`Dockerfile.single` builds the frontend and gateway pinned Git submodules with
the agent/MCP source into one image. `scripts/single_container.py` migrates
Neon, starts four supervised processes, and exposes only the Next.js port.
`render-single.yaml` deploys it on a Render Free web plan while external Neon,
Layerbase, and Groq remain configured as secrets. This is separate from the
existing four-service paid Blueprint.

## Temporary Render package

The repository owns `render.yaml` and a shared agent/MCP Docker image. The
Blueprint references the frontend and gateway repositories, wires internal
hostports, and accepts Neon, Layerbase, and Groq secrets during Render setup.
The gateway migrates the found-report schema at startup. Browser API requests
use the frontend's same-origin Next.js proxy.

**Date:** 2026-11-13  
**Status:** MVP Pivot — Laser-focused on **"I Found a Child: Safe Guidance & Ethical Intake"**  
**LLM Engine:** Groq (`openai/gpt-oss-120b` default; configurable) via `langchain-groq`
**Workspaces:** `ShelterApp ui` (Next.js 14), `ShelterAppUiBackend` (FastAPI), `WayFindMCPClient` (FastAPI + LangGraph + FastMCP)

## Implemented update — runtime guidance context, 17 November 2026

- [x] Preserve the supplied found-child reference in `docs/reference/found_child_user_guidance.txt`.
- [x] Add the MVP runtime knowledge asset at `mcp_client/knowledge/found_child_guidance.md` and load it through `mcp_client/conversation_context.py`.
- [x] Inject guidance and recent dialogue into LLM follow-ups, guidance-node answers and final LLM-response fallbacks; guidance model failure is explicit.
- [x] Keep conversation audio recording/transcription post-MVP; prevent the runtime guide from promising unimplemented recording, biometric matching or authority notification.
- [ ] Complete the separate audit backlog: heuristic-free routing/extraction, intake contract repairs, unknown/correction behavior, idempotency, durable persistence, receipt UI and safe public APIs.

The historical completion labels and 1098 references below do not establish
current deployed behavior. Use the runtime policy's regional contact records
for model guidance and the 17 November workspace audit for outstanding work.

---

## 🎯 MVP Pivot: The "Found Child" Crisis Guidance Pitch

> **Pitch Narrative:**
> *"Imagine you find a child alone on the street. What should you do? Call the police? An orphanage? Post their photo on WhatsApp or Facebook groups? What is the right approach? If you don't know, don't worry — Wayfind will guide you."*

### MVP Core Capabilities (In-Scope Demo):
1. **Trauma-Informed Crisis Guidance:** Immediate ethical & legal protocols (stay in public, do not post photos to WhatsApp/social media, contact Child Helpline 1098).
2. **Progressive Found-Child Intake:** Conversational extraction with inline mini-forms (`request_information`) and explicit "Unknown" toggles.
3. **Safe Anonymous Case Reference:** Generates and presents a non-sensitive case reference card (`WF-FOUND-XXXX`) while notifying backend records.

### Post-MVP Roadmap (Presented as Pitch Vision):
- **Missing Child Reporting:** Parent intake with temporal window search.
- **Deterministic Match Engine & HITL Verification:** Mathematical multi-attribute scoring without LLM hallucinations.
- **Masked Twilio Gateway:** Anonymous voice/SMS bridge connecting verified guardian and finder.

---

## 📅 Phased Implementation Roadmap

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ Phase 1: End-to-End Browser Flow (Zero External Dependencies — Mock-Backed)           │
│   • Inline dynamic form prompts (`request_information`) with "Unknown" toggles         │
│   • Inline photo capture (`request_image`) & Case Reference Card (`review_pending`)    │
│   • Backend `user_form_response` event bridge & audit bug fixes                        │
│   • Pre-seeded flow verification from the Single Landing Page                          │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Phase 2: PostgreSQL Persistence & Child Registration                                   │
│   • PostgreSQL 16 + PostGIS schema (Guardians, Children, SOS Beacons, Found Cases)    │
│   • Live `PostgresClient` queries replacing mock records                               │
│   • Child Pre-Registration REST API (`REGISTERED_SAFE`)                               │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Phase 3: Biometric AI & Knowledge Vector Base                                          │
│   • InsightFace 512-D ArcFace embedding service (Top 3-5 candidate matching only)     │
│   • Qdrant Vector Store + RAG for local laws, helpline 1098 & shelter directories      │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Phase 4: Shelter Staff Portal & Progressive Alerts                                     │
│   • Human-in-the-Loop staff review queue UI (`/shelter/cases`)                         │
│   • Phase 1 (Immediate notification) & Phase 2 (Verified rescue / Masked call)         │
│   • Twilio Voice/SMS proxy bridge                                                      │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Phase 5: Production Hardening, Encryption & Docker Deploy                             │
│   • AES-256 field encryption for child PII                                             │
│   • Redis Pub/Sub durable SSE event broker                                             │
│   • Docker Compose orchestration for all microservices                                 │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

### Phase 1: Interactive Browser Flow & Agent Handshake (✅ COMPLETED)

- [x] **Agent Core Bug Fixes:** Fixed `result.guidance` attribute and removed duplicate health route.
- [x] **Backend Event Bridge (`ShelterAppUiBackend`):** Handled `user_form_response` & `user_image` events.
- [x] **Frontend Handshake (`ShelterApp ui`):** Built `InlineFormCard`, `InlineImageUploadCard`, `InlineCaseReviewCard`, and wired `sendFormResponse()`.
- [x] **Zero Build Errors:** Verified Next.js 22 static pages build cleanly.

---

### Phase 2: PostgreSQL Persistence & Child Registration (✅ COMPLETED)

- [x] **PostgreSQL 16 + PostGIS Setup:** Created complete DDL schema script in [`db/schema.sql`](file:///e:/React/Shelter/ShelterAppUiBackend/db/schema.sql).
- [x] **Live Service Endpoints in Backend:** Implemented `POST /api/children/search`, `POST /api/children/found`, `GET /api/cases/{reference}`.
- [x] **Child Pre-Registration API:** Implemented `POST /api/guardians/register-child` and `GET /api/guardians/{id}/children`.
- [x] **Landing Page Drawer Sync:** Dynamic fetching and selection of registered children.

---

### Phase 3: Biometric Vision AI (Separate Service — To Be Done Later) & RAG Vector Base

> [!NOTE]
> **Biometric Vision Microservice Design & Future Integration:**
> The Biometric Face Embedding & Matching service will be built as a separate standalone microservice with two primary functions:
> 1. **Image to Vector (`POST /api/biometrics/embed`):** Computes 512-D ArcFace/InsightFace feature embedding vectors for baseline and intake photos.
> 2. **Candidate Matching (`POST /api/biometrics/match`):** Computes cosine similarity between query embedding and pre-filtered candidate vectors.
>
> **Decoupled Architecture & Guardrails:**
> - **Significance Gating:** Biometric scanning is **never called blindly or on full database scans**. It is triggered in [`evaluate_candidates`](file:///e:/React/Shelter/WayFindMCPClient/agent/nodes/evaluate_candidates.py) **only if** `significance_score >= 0.60` (strong demographic/metadata match).
> - **Pure Deterministic Scoring (Zero LLM):** [`evaluate_evidence`](file:///e:/React/Shelter/WayFindMCPClient/agent/nodes/evaluate_evidence.py) evaluates evidence deterministically using normalized weights without LLM dependency.
> - **Loose Coupling:** The application uses [`ImageBackendClient`](file:///e:/React/Shelter/WayFindMCPClient/services/image_backend_client.py) with graceful mock fallback when `IMAGE_BACKEND_URL` is unconfigured.
>
> **How to wire the future Biometric service:**
> 1. Launch biometric service on `IMAGE_BACKEND_URL` (e.g. `http://localhost:8003`).
> 2. Set `IMAGE_BACKEND_URL=http://localhost:8003` in `WayFindMCPClient/.env`.
> 3. Zero changes needed to LangGraph core logic or UI.

- [ ] **Qdrant Vector Database (Port 8002):**
  - Ingestion pipeline for child protection SOPs, helpline numbers (1098), and shelter directories.
  - Vector similarity query endpoint for `RagClient`.

---

### Phase 4: Shelter Staff Portal & Progressive Alerts

- [ ] **Shelter Staff Dashboard (`/shelter/cases`):**
  - Review queue for candidate matches with score breakdowns.
  - Staff actions: **Approve Match** (triggers Phase 2 alerts) or **Reject** (routes to no match).
- [ ] **Two-Phase Notification Engine:**
  - Phase 1 immediate acknowledgment SMS.
  - Phase 2 verified shelter address + passkey dispatch.
- [ ] **Twilio Masked Proxy Bridge:**
  - Anonymized voice and SMS bridge between finder and guardian.

---

### Phase 5: Production Hardening & DevOps

- [ ] **Security & Cryptography:**
  - AES-256 GCM field-level encryption for guardian phone numbers, national IDs, and exact coordinates.
- [ ] **Infrastructure & Durability:**
  - Redis Pub/Sub for cross-worker durable SSE streams.
  - Docker Compose file connecting Next.js, FastAPI Gateway, LangGraph Agent, PostgreSQL, Redis, Qdrant, and InsightFace.

---

## 🔑 Configuration & Environment Matrix

| Secret / Config Key | Destination | Default / Fallback | Production Requirement |
|---|---|---|---|
| `LLM_PROVIDER` | `WayFindMCPClient/.env` | `groq` | `groq` \| `gemini` \| `openai` |
| `GROQ_API_KEY` | `WayFindMCPClient/.env` | None (required) | Live Groq API key (`gsk_...`) — **active provider** |
| `GEMINI_API_KEY` | `WayFindMCPClient/.env` | None (optional alt) | Google AI API key |
| `DATABASE_URL` | `ShelterAppUiBackend/.env` | Mock memory in `PostgresClient` | `postgresql+asyncpg://user:pass@host:5432/wayfind` |
| `REDIS_URL` | Backend & Agent `.env` | In-memory session fallback | `redis://localhost:6379/0` |
| `S3_BUCKET` / `R2_BUCKET` | `ShelterAppUiBackend/.env` | Local temporary directory | S3 / Cloudflare R2 bucket credentials |
| `TWILIO_ACCOUNT_SID` & `TOKEN` | `ShelterAppUiBackend/.env` | Mock logger | Live Twilio credentials for SMS/Voice |
| `QDRANT_URL` & `API_KEY` | `WayFindMCPClient/.env` | Static YAML fallback | Live Qdrant cluster |
# Current found-child write behavior

The report submission path requires the gateway and committed PostgreSQL
receipt. Synthetic success fallbacks have been removed from the node, MCP
wrapper, tool and downstream HTTP client.
The submit node attaches a stable per-draft submission ID for database
idempotency. Draft IDs bind confirmation/cancellation and distinguish an
explicit new report from a retry. The local shared Redis provider is Layerbase
over TLS; agent state keys use `wayfind:agent-state:` and gateway sessions use
`wayfind:session:`. A synthetic live namespace/two-turn test passed.
An authenticated internal snapshot route returns a minimal current review or
committed receipt event for gateway-mediated refresh without exposing raw state.
Receipt narration reflects irregular sole-admin review without a guaranteed
response time or an automatic authority alert.
Found-child draft state includes per-field known/unknown/declined status, with
unasked represented by absence. Form selections and typed model output update
it; later facts replace unavailable statuses.
The MVP conversation policy is English-only. Urdu and Roman Urdu are deferred
until a later evaluated language rollout.
The found-child completeness route offers one optional observation per turn
and records that it was offered. Unknown/declined optional details are not
repeated. An explicitly unavailable location ends that turn with safety and
direct-authority guidance, without a receipt.
The report node emits a summary and waits for explicit confirmation. Failure
or correction resets the confirmation flag.
Committed-report and generic tool-failure messages no longer imply staff
review, matching, callback or staff notification.
The public case-status branch is deferred, and its internal MCP/HTTP adapters
no longer fabricate an `under_review` status when the backend fails.
The agent now gates missing-child search, registration and shelter-search
intents before extraction/search under `ENABLE_DEFERRED_FEATURES=false`.
Both agent and gateway flags require explicit activation for roadmap work.
The agent `/ready` endpoint is authenticated and checks nondefault credentials,
provider/model configuration, initialized model, Redis and MCP SSE reachability.
The gateway probes agent `/ready` instead of process-only `/health`.
Live provider intent/extraction errors now propagate instead of invoking
regex/keyword fallback; no-key mode retains legacy demo heuristics.
Fresh text turns are reclassified, so a guidance question can interrupt a
found-child intake. Groq structured extraction uses JSON Schema output instead
of function calling, verified by synthetic live intent/extraction tests.
The first found-child assistant turn emits reviewed safety actions before a
missing-location question, with a persisted `found_safety_delivered` flag.
Model guidance timeout still returns static safety help.
The found-child runtime policy is location neutral and does not require
matching or a province/city before collecting a report.
The completed report event includes the backend timestamp for the UI receipt.
The receipt carries `schema_version=FoundChildIntakeV1`, and agent age/height
bounds align with gateway validation.
The confirmation summary includes all known, relevant intake details before
the write gate opens.
Structured model corrections now replace earlier facts and validate the
merged report; approximate ages use range bounds.
Found-child intake now requires the finder's full name and phone before a
record can be confirmed or submitted. Groq extraction accepts contact from
ordinary chat; optional child observations remain skippable. The first safety
message leads with emergency action in four brief paragraphs separated by
blank lines. Follow-up and guidance calls use short structured output with
length and format checks. Invalid guidance returns
reviewed static safety copy. The private review shows contact; the receipt
does not. Found-child questions are chat turns, not inline form cards.
The follow-up output optionally includes a brief grounded acknowledgment.
Grounded numeric facts are valid in that acknowledgment. A malformed follow-up
uses a short question for the active field; an actual model call failure still
returns an honest recoverable error.
Runtime guidance v5 names the Karachi found-child reporting role, prioritizes
calling for help, and keeps report intake calm and progressive. The intent
classifier has explicit found-child answer context. While a found draft is
open, a misclassified clothing answer cannot enter deferred missing-child
search; guidance questions still interrupt normally.
The MCP guidance tool prefers reviewed Karachi static YAML over an unavailable
RAG service's generic fallback; found-child guidance names police 15 and
Rescue 1122 and does not promise an official case reference.
The snapshot route restores unfinished found intake as a chat question, while
review and receipt snapshots keep their explicit events.
Optional follow-ups now carry their field name and draft ID in agent events.
Skip submits an explicit unknown field status; Clear draft resets an unfinished
report, while Start another report dismisses a receipt without deleting the
saved record. Finder-contact questions refer to a possible verified parent or
guardian handover without promising contact or matching.
Resetting or starting another draft now preserves found-child scenario context;
a location-only reply advances to a specific question instead of a generic
unknown-intent fallback.
Pre-fix sessions with an open found draft ID are recognized by the intent
guard, so retrying a location in that session also advances intake.
Recovery uses the current missing field for a specific question when prior
assistant wording is absent from the stored state.
An optional isolated biometric Dockerfile and checksum-verified model fetcher
are prepared. The current Docker host is unavailable, so image build and
runtime startup are not yet verified. The single-container Docker context now
includes pinned submodules and excludes nested local secrets and build outputs.
