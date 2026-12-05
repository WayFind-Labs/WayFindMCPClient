# Wayfind implementation plan after the found-child prototype

Updated 3 December 2026. This plan supersedes the old phase labels where they imply that demo stubs are working public features. The existing found-child conversation and durable report are the baseline.

## Working context

- Start with Karachi, English, and the existing Next.js → gateway → agent architecture. Neon stores confirmed reports; Layerbase Redis stores short-lived sessions; Groq handles conversational extraction and guidance.
- The finder journey already records a found-child report. The other two home cards now open report-only journeys when their deployment flags are enabled.
- A report receipt means Wayfind stored a report. It does not mean a child was found, a match was made, or an authority was contacted.
- Existing in-memory guardian records, seeded search results, and simulated matching are not acceptable sources for these journeys.

## Phase 1 — Accept missing-child reports and advance registrations

Progress, 2 December: versioned backend contracts, separate idempotent Neon
tables, and authenticated internal submission/readback routes are implemented.
Backend tests cover the contract, route authorization, private receipts and
duplicate submission. The migration ran against configured Neon, and an opt-in
synthetic test passed for both types, cross-repository readback, retry and
cleanup.
Progress, 2 December: the agent now has distinct English report-only role
prompts, Redis-backed draft fields, first-turn Karachi guidance, one-field
questions, confirmation and receipt events, and restart snapshots. The path
is behind `ENABLE_REPORT_ONLY_INTAKES` (default false locally, true in Render).
The older search and guardian graph branches remain
disabled for public sessions.
The report-only extractor now classifies safety interruptions with Groq; the
agent answers common emergency, photo-sharing and private-transport questions
without discarding the draft or moving to search. Frontend review/receipt
actions and build-time-gated cards are implemented.
Synthetic full flows through the local gateway, agent, MCP, Groq, Layerbase
and Neon passed for both types, including review, confirmation, idempotent
retry, private readback and test-row cleanup. A browser check with both local
flags on reached a `WF-MISSING` receipt and a `WF-REGISTER` receipt; the latter
restored after reload. The two browser test rows were removed from Neon. One
missing-child browser run needed follow-up questions even when several facts
were supplied together. A focused second extraction pass now rechecks required
fields missed in dense messages; live Groq checks cover colloquial Karachi
wording, terse corrections and multi-fact registration.
The two report-only cards and agent flag are enabled in the single-container
and four-service Render definitions. The Docker image has not been built on
this Windows host because Docker is unavailable here.

### 1. Shared durable intake contract

- [x] Define versioned `MissingChildReportV1` and `AdvanceChildRegistrationV1` contracts. Include reporter/guardian name and phone, child description, location and time where relevant, confirmation, idempotency key, receipt and timestamp. Mark optional/unknown fields explicitly.
- [x] Add independent Neon tables and migrations with unique submission IDs and private payloads. A report must survive restart and a retry must return the same receipt. Fail closed if storage is unavailable.
- [x] Provide authenticated internal submit/readback endpoints for the agent. Never expose a public list of reports, guardian contacts, or registered children.
- [x] Wire typed agent/MCP submission clients to both private gateway routes. A gateway error or malformed response must fail closed without inventing a receipt.

### 2. Missing-child reporting journey

- [x] Add a distinct English agent role prompt and session state for missing-child *reporting*. Lead with concise Karachi emergency guidance and state that Wayfind does not contact police or search automatically.
- [x] Gather who is reporting, a callback number, child's name or description, last seen location and approximate time, and any useful optional observations one question at a time. Handle corrections, unknown answers, safety interruptions and expired drafts.
- [x] Show a private review summary and require explicit confirmation before storing. Show a copyable `WF-MISSING-…` receipt only after database commit; retries must not duplicate reports.
- [x] Improve multi-fact extraction so a complete message does not trigger needless repeat questions. Rehearse natural Karachi phrasing and terse corrections with Groq.
- [x] Enable the home card only when an end-to-end synthetic browser test passes. Label it “Report a missing child”; do not claim search or matches yet.

### 3. Advance child registration journey

- [x] Add a distinct English agent role prompt and session state. Explain that registration stores supplied information for later use but does not verify guardianship or monitor the child.
- [x] Gather guardian name and phone, child's name, age or date of birth, and optional distinguishing details. Do not require national ID or photo in this first slice.
- [x] Show review and explicit confirmation before storing. Show a copyable `WF-REGISTER-…` receipt only after commit. Keep registrations excluded from missing/found candidate searches.
- [x] Enable the home card only after synthetic browser submission, retry, refresh and readback pass.

### 4. Cross-service release evidence

- [x] Unit and contract tests cover schema validation, authorization, duplicate submissions, lost responses, failure and correction paths, and private fields on receipts.
- [x] Verify both journeys with Groq, Layerbase and Neon using synthetic data, including snapshot/readback and cleanup. Update privacy, help, README, context skills and home copy to describe exactly what is live.
- [x] Place the Karachi safety notice inside the scrollable message list for found/missing journeys, leaving the composer outside it. A local browser check confirmed the notice is in the auto-overflow chat container on 2026-12-05.
- [ ] Verify the single-container image and deployment startup after migrations change. Keep deferred search and public deployment media routes disabled until configured.
  - [x] Correct the Docker build context to include pinned frontend/gateway submodules and exclude nested local secrets, model files, dependencies and build output. Full agent suite passed; Docker image build remains unverified on this host.
  - [x] Add default-off private-media build/runtime flags and Render secret placeholders to both deployment templates. The single-container launcher isolates R2 and encryption credentials to the gateway and fails early when image mode lacks required secrets; 175 agent tests passed. Docker image builds remain unverified on this host.

## Phase 2 — Biometric foundation

- [x] Build an isolated, private-key face embedding endpoint using checksum-pinned OpenCV YuNet/SFace int8 models and versioned 128-value vectors. A real adult sample yielded a vector; a blank image was rejected. The normal agent suite passed (170 tests). This is technical validation, not child matching accuracy.
- [x] Add encrypted, versioned face-vector storage separate from report receipts. Private write/readback routes require a dedicated worker key, candidate reads cap at 20 explicit asset IDs, and image deletion removes its vector. Synthetic Neon storage/readback/deletion passed; 55 gateway tests pass.
- [x] Add a durable private worker queue: face upload schedules a job with its image metadata; a separate process decrypts the asset in memory, calls the isolated model, writes the encrypted vector, and retries transient failures. Synthetic Neon lease/save/cleanup and mocked model/storage paths passed; 58 gateway tests pass.
- [ ] Run the worker end to end with a real private S3-compatible bucket and the isolated model service; measure memory, throughput and recovery after process restart.
  - [x] Rehearse one adult-sample job through encrypted R2 storage, Neon queue, local isolated face model HTTP and encrypted vector persistence, with synthetic cleanup. Passed 2026-12-04; no child performance claim.
  - [x] Verify a failed model call leaves a delayed Neon job that a fresh worker instance can complete from encrypted R2 storage; synthetic retry rehearsal passed.
  - [ ] Measure deployed resource use and throughput, verify process supervision/lease expiry under interruption, and deploy the private service only after safety gates.
- [ ] Evaluate ordinary phone finger-photo capture quality before any fingerprint matcher. Store finger photos only as private evidence for now; never claim a verified fingerprint scan.
- [x] Add an opt-in report-bound image route, metadata migration, image decode and EXIF removal, AES-GCM encryption and S3-compatible ciphertext adapter. Unit tests passed; migration 003 applied to configured Neon. A synthetic R2 ciphertext round trip has passed.
- [x] Prepare optional three-photo UI after a saved report with explicit acknowledgement: one face, one left hand, and one right hand. The in-page camera shows a framing guide, with a file picker fallback. The gateway enforces one active image per slot and exposes a session-bound filled-slot list for refresh. Migration 011 applied to Neon; a synthetic three-image R2/Neon upload/readback/duplicate/delete route test and a flag-on production frontend build passed 2026-12-05. Matching flags remain off.
- [x] Configure a private S3-compatible bucket and secret encryption key, test an actual encrypted upload, private readback/decryption and deletion, and verify no public object access. Synthetic R2 round trip passed; former `r2.dev` URL denied the known test object with HTTP 401. Image flags remain off for other pending rollout checks.
  - [x] Select Cloudflare R2 bucket `wayfind`; configure its account endpoint and a generated encryption key in ignored local backend `.env`. The R2 adapter now uses region `auto` and path-style addressing, with 74 gateway tests passing.
  - [x] Obtain bucket-scoped R2 Object Read & Write credentials, disable the `r2.dev` Public Development URL and any custom public domain, then verify private ciphertext upload/readback/deletion. The bucket owner confirmed no custom domain; synthetic test passed on 2026-12-04.
  - [ ] Configure bucket-scoped R2 runtime credentials and the encryption key in Render secrets before deploying image services; verify the deployed path.
  - [ ] Use a bucket-scoped Object Read & Write token for the running app; keep admin-level credentials out of runtime secrets after this bucket-settings audit.
- [x] Add admin-only private image readback/deletion and purge found-child images before found-case closure. A failed object deletion keeps closure retryable; 50 gateway tests pass.
- [x] Delete linked images on missing-case closure or registration withdrawal before child details are removed. A synthetic Neon test verified closure tombstones and cleanup; 53 gateway tests pass.
- [x] Support active encryption key rotation with an old-key readback ring; tests verify old assets remain readable only while their old key is configured.
- [ ] Verify provider backup/version expiry and re-encrypt or delete assets before retiring an old key. Add a reviewed public privacy/consent explanation and end-to-end browser checks.
  - [x] Rehearse the gated FastAPI HTTP upload, admin no-store readback and deletion routes with synthetic media against real R2 and Neon. Privacy acknowledgement was required; the test used an injected session receipt.
  - [x] Fail gateway readiness when an active image references a missing or malformed old encryption key while image services are enabled.
  - [x] Revise public privacy and upload copy for encrypted private storage, metadata removal, admin review, image-only evidence without matching, case closure/deletion and no conversation recording. Flag-on production frontend build passed 2026-12-05.
  - [x] Verify a real browser session can confirm a synthetic found report, upload face/left-hand/right-hand placeholder PNGs through the UI, and restore all three filled slots after refresh. The report and all three R2 objects were removed after the check on 2026-12-05. The browser had no usable camera stream, so live camera capture remains unverified.
  - [x] Confirm with the R2 bucket owner that no Bucket Lock, object expiration, external backup or replication rules are configured. With updated admin credentials, a direct S3 check on 2026-12-05 read one enabled default lifecycle rule: abort incomplete multipart uploads after seven days, with no object expiration or transition. `GetBucketVersioning` returned no status, but Cloudflare documents that operation as unsupported, so this is not proof of a version-retention policy. Provider internal backup/version expiry remains unverified.
  - [ ] Verify live camera permission/capture and mobile framing on a camera-equipped device, provider internal backup/version expiry, and old-key retirement procedure before public deployment enables uploads.
- [ ] Design private photo consent, access, deletion and retention before capture; accept images only from authorized case workflows. Verify file type and bytes, remove unnecessary metadata, and use private storage.
- [ ] Build an isolated embedding service with versioned model and vector format. Store embeddings separately from public report receipts; support deletion when the source record closes.
  - [x] Prepare an opt-in private model image with commit-pinned, SHA-256-verified OpenCV files. Model fetch behavior and local pinned files were verified; Docker runtime build remains open.
- [ ] Test image quality, failure handling, model version changes and candidate-limited retrieval with synthetic/consented test images. An embedding is never an identity decision.

## Phase 3 — Initial matching

- [x] Build real candidate retrieval from active missing and found reports. Keep advance registrations out until an authorized guardian activates a missing report. No seeded demo cases in production paths. Private PostgreSQL keyset pages are gated, synthetic Neon-verified and contact-free; public search remains disabled.
- [x] Measure retrieval needs before adding another database. On 2026-12-04 Neon held 3 active found reports and 0 active missing reports; the active-page query is indexed for growth. A separate recent-case store is not needed at this scale. Reassess with latency and volume evidence; if introduced, keep it to about one month with PostgreSQL as source of truth.
- [x] Add deterministic evidence scoring and a limited biometric comparison over shortlisted candidates. Persist evidence and uncertainty. Never turn absent attributes or zero scores into confidence. Private `triage-v1` evaluation stores separate support/conflict signals; face cosine is uncalibrated and available only for 1–20 selected active cases when embeddings are enabled.
- [x] Route potential matches to an authorized human decision; no automatic contact disclosure, location disclosure or reunification claim. The admin-only decision is audited as `potential` or `dismissed`, never identity verification. Synthetic tests cover coincidental overlap, missing data and stale closure; no public match result exists.

## Phase 4 — Improve matching and case handling

- [ ] Measure and tune location/time windows, missing data tolerance, score calibration and candidate recall against a reviewed evaluation set.
  - [x] Add an offline labeled-pair evaluation harness for recall at k and mean reciprocal rank; synthetic tests catch a missed top-ranked pair.
  - [ ] Obtain consented, reviewed child-case labels, measure real candidate recall and false matches, then tune and calibrate before any user-facing match claim.
- [ ] Build authenticated report review, case status, audit trail, closure and verified guardian handover. Add controlled notifications and masked communication only after verified decisions and delivery evidence.
  - [x] Sole-admin API can list and read private missing-child and advance-registration reports; match triage decisions have a private audit trail. No public admin panel or handover claim.
  - [x] Add a private non-identifying status event history for found, missing and advance-registration records, with admin-only readback and synthetic Neon verification.
  - [ ] Add verified guardian handover evidence, and controlled notifications or masked communication after operational review.

## Phase 5 — Additional capabilities

- [ ] Evaluate Urdu and Roman Urdu with safety and extraction tests.
- [ ] Add optional media and conversation recording/transcription only with consent, private storage, review, redaction and deletion controls.
- [ ] Add shelter workflows and useful streaming only when operations and latency evidence justify them.

## Phase 6 — Public launch

- [ ] Establish staffed ownership, monitored contact channel, privacy/retention policy, access controls, backups, recovery and provider data-use review.
- [ ] Run security, concurrency, accessibility, mobile dialer and deployment rehearsals. Remove misleading copy and prove every public claim against the running service.

## Implementation rule

Complete and verify each checkbox before marking it done. Keep cards disabled until their complete path stores a real record and returns a truthful receipt. Commit verified units locally and sync the frontend/gateway submodule pointers in the deployment repository. Do not enable legacy deferred routes wholesale.
