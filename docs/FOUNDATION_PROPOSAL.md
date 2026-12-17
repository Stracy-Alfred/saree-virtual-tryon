# Engineering foundation proposal

Status: Phase 1 proposal for owner review; no stack, architecture, retention policy or implementation approved.
Authority: [PRD](PRD.md) v1.0, especially §§11–18, 20–22, 24, 26–28; the owner's Phase 1 assignment.
Evidence boundary: repository/environment observations are in [assessment](ASSESSMENT.md); model feasibility is untested. Technical alternatives below are unresearched candidates, not library recommendations or verified capability claims.

Approved public-source AI/licensing/performance findings now appear in the [joint feasibility review](../research/FEASIBILITY_REVIEW.md). They do not select the backend languages or deployment alternatives below. The main new interface risks are undraped-textile topology, observed-region provenance, separate component/data rights, and hosted retention/deletion compatibility; none authorises implementation or a changed policy.

## Proposed structure and alternatives

Prefer evaluating a small modular application with an isolated, replaceable inference worker before distributed services. This is a recommendation to investigate, not a selected architecture.

| Candidate | Benefit to investigate | Cost / failure / maintenance concern | Evidence before selection |
|---|---|---|---|
| One process with internal modules | Fewer deployment and communication components | Inference crash or memory exhaustion can disrupt sessions/API; cancellation may be limited | Crash isolation, memory and responsiveness tests |
| Modular backend plus bounded worker process | Separates request handling from compute failure; replaceable engine | Job state, worker lifecycle and IPC add complexity | Measured engine runtime/memory; cancellation/recovery experiment |
| Distributed services and durable queue | Independent scaling and fault domains | Network failures, duplicate delivery, operational cost and broader secrets/access surface | Validated multi-store load or reliability need; do not introduce initially by default |

Deployment alternatives remain local-store compute, cloud compute, or a hybrid. Local compute trades network independence for onsite hardware/support and physical exposure; cloud trades shared compute management for network latency, transfer cost and external data processing; hybrid adds routing, reconciliation and duplicate storage. No deployment, vendor, data region or external transfer is authorised.

| Proposed boundary | Responsibility | Contract and constraints |
|---|---|---|
| Tablet / presentation | Consent explanation, capture guidance, metadata, progress, result disclosure | Receives capability/validation guidance; does not infer permission from a hidden UI control |
| API / communication | Authenticate, authorise tenant/session, validate bounded messages, correlate requests | Transport independent application calls; HTTPS required by PRD; concrete transport/version open |
| Identity / access | Retail staff roles, tenant membership, session ownership | Server checks each asset/job/result/delete request; provider and session credentials undecided |
| Application / session | Consent state, trials, idempotency, cancellation, expiry | Coordinates lifecycle; contains no model-specific tensors, prompts or SDK calls |
| Image processing | Safe decode, orientation, region coverage, masks and protected regions | Versioned derived assets with provenance and uncertainty; no silent missing-detail fabrication |
| Engine adapter | Prepare customer/garment, generate, assess, cancel and release | Capability manifest and typed engine-neutral inputs/results; may reject unsupported work |
| Job / resource manager | Admission, deadlines, queue/concurrency bounds, backpressure, recovery | Include only justified background scheduling; queue technology and limits remain open |
| Data access / temporary assets | Business metadata, private images, cache expiry and deletion | Separate lifecycles and access; no public photo links or automatic photo backups |
| Observability / operations | Privacy-safe metrics, resource use, failure classes, rollback evidence | No image bodies, facial embeddings or upload credentials in logs |
| Test / deployment | Contract tests, controlled fixtures, reproducible builds, recovery drills | Experiment configuration stays separate from approved release configuration |

Backend language/runtime candidates include Python, TypeScript/Node.js, and a .NET/JVM family backend with a language-neutral inference boundary. These are names for later comparison only: compatibility, versions, SDK support, security support periods, deployment footprint and performance have not been researched. Compare team familiarity and engine integration against duplicated runtimes, dependency maintenance, safe image handling and resource isolation. No framework or database is selected.

Persistence candidates: temporary files plus minimal metadata for an isolated experiment; relational records plus private asset storage for durable sessions/tenant constraints; embedded storage for a single installation versus managed/shared storage for multi-store operation. Recovery, transactional lifecycle transitions, erasure, access checks, backup scope and cost must determine the choice. In-memory state alone cannot demonstrate crash-safe deletion or duplicate prevention.

## Conceptual API and engine contracts

Operation names are conceptual, not final URLs, HTTP semantics, schemas or an OpenAPI contract. Numeric bounds, role names, timeout values and schema versions require approval and evidence.

```text
StartSession(consentReceiptRef, proposedCapabilities) -> sessionRef, expiresAt
RegisterAsset(sessionRef, kind, mediaType, byteCount, checksum) -> privateAssetRef
ValidateInputs(sessionRef, customerRef, garmentRefs, garmentMetadata)
  -> supported | recapture | unsupported, issues[], uncertainty[]
SubmitTrial(sessionRef, inputRefs, metadata, idempotencyKey)
  -> jobRef, state, acceptedCapabilities
GetTrial(jobRef) -> state, stage, resultRef?, qualityIssues[], safeError?
CancelTrial(jobRef) -> cancellationState
EndSession(sessionRef) -> deletionState, deletionReceiptRef
Engine.describe() -> version, supportedInputs, styles, limits, cancellationCapability
Engine.prepare(inputs, consentScope, deadline, resourceBudget) -> scopedHandles, issues
Engine.generate(handles, metadata, deadline, cancellationToken) -> candidate, provenance
Engine.assess(candidate, protectedInputs) -> decision, measuredChecks, uncertainty
Engine.release(handles) -> releaseOutcome
```

Proposed record minimums: `Session` has opaque ID, tenant/staff scope, consent reference, state and expiry; `Asset` has session, kind, private location, byte/dimension bounds, provenance and expiry; `Trial` has scoped input references, canonical request fingerprint, engine/config version, state, timestamps, quality decision and result reference. `ConsentReceipt` stores approved purpose/version/time and withdrawal evidence; content and retention are unresolved. `DeletionRecord` records status and scope without reproducing personal data. Avoid persistent face profiles or embeddings.

An engine returns explicit unsupported/error outcomes and uncertainty, not only an image. It declares whether inputs need additional views, preprocessing, compute or style constraints. Application code must not promise output for inputs beyond that declared, validated support envelope. Handles must be session-scoped and expire; remote adapters need separately approved privacy and processing contracts.

Proposed lifecycle: consent recorded → session active → private upload → validation → admitted/queued → preparing → generating → assessing → ready/rejected/failed. Cancellation/expiry can interrupt any stage; session close blocks new work and result access, cancels jobs, deletes personal originals/derivatives/caches/previews, and verifies completion. Deletion is a separate observable state (`pending`, `verified`, `failed`) so a failed delete never appears complete. Retry failed erasure safely and alert with opaque references. Crash recovery must reconcile orphaned jobs/assets and expiry.

Reuse customer preprocessing only within the authorised active session. Cache keys include tenant/session, input provenance, processing version, model/config compatibility and consent scope; bound cache size and lifetime. No cross-customer reuse. Changes in consent, image, geometry inputs or engine compatibility invalidate affected handles. Cancellation can race completion: terminal transitions and delivery authorisation must prevent publishing a late result after close/withdrawal.

## Backend operational proposals

| Concern | Proposed behaviour for review | Still unknown / verification |
|---|---|---|
| Upload validation | Authorise before accepting; bound bytes, count, decoded dimensions and expansion; validate actual type; safe decode; strip unnecessary metadata; reject malformed content and remote-fetch inputs | Allowed formats, limits, orientation/colour handling, quarantine and decoder tooling |
| Input quality | Return actionable recapture for blur, obscured body, insufficient textile coverage; preserve uncertainty; validate metadata enum/range/length server-side | Measurable support envelope and thresholds; no invented “complete saree” rule |
| Errors | Stable machine code, safe user message, request/job ID and bounded retry guidance; omit stack traces, paths, image data and tenant information | Final code taxonomy/transport mapping; distinguish rejection from infrastructure failure |
| Deadlines | Budget upload, queue, preprocessing, inference and delivery; enforce server deadlines and expiry; bounded progress states | Timeout values and worker interruption support require experiments |
| Cancellation | Propagate intent through adapters; stop/terminate isolated work when safe; release buffers and suppress late delivery | Some engines may not interrupt immediately; prove cleanup and crash behaviour |
| Idempotency | Scope key to tenant/session/operation; bind to canonical input fingerprint; repeat returns same job; conflict on changed payload; atomic admission | Key lifetime/durable store and crash reconciliation to select |
| Retries | Bounded transient retries with backoff/jitter and existing idempotency key; no blind retry of invalid inputs or quality rejection; recheck consent/expiry | Retry counts/deadlines and duplicate paid-inference prevention |
| Resource bounds | Admission by measured CPU/RAM/VRAM capacity; cap queue, uploads, temporary disk, per-session trials and concurrent work; reject/backpressure clearly | All numeric caps pending measured working set, fairness and owner load target |
| Recovery | Worker health checks, OOM handling, safe release, failed-job reconciliation, controlled warm-up/reload and rollback | Recovery times, availability targets and cache strategy unvalidated |
| Monitoring | End-to-end and stage timestamps, queue, memory, failures, erasure, cost estimates; opaque tenant/request scope | Retention, alert thresholds and operational access approval |

Authentication cannot be postponed to a public or shared real-customer service because FR-15 is labelled Pilot: PRD §§13/15 also require authenticated requests, authorisation and privacy. An isolated experiment using approved nonpersonal fixtures has a different exposure. Resolve this scope explicitly before implementation; no authentication provider or permanent policy is chosen here.

Model-independent foundations could include contract definitions, lifecycle state tests, a fake engine, bounded validation and deletion orchestration. They require explicit architecture-scoped owner approval before code. AI results still determine engine input shape, preprocess reuse validity, supported dimensions/style, worker isolation, asynchronous flow, resource caps, placement and warm-up. A fake adapter proves control flow only; it cannot prove image fidelity, latency or GPU feasibility.

## Proposed security/privacy review

Trust boundaries: customer ↔ salesperson/tablet; tablet ↔ API/network; API ↔ job worker/image decoder; worker ↔ private storage; tenant A ↔ tenant B; operations ↔ production data; approved environment ↔ any external model/vendor. Assess malicious staff, stolen tablets, forged requests, hostile uploads, leaked asset references, compromised dependencies, worker escape, denial of service, cache leakage, backup resurrection and deletion races.

Proposed least privilege: separate operational/service identities, private scoped asset access, no arbitrary URL/file reads from model input, no unnecessary decoder/worker network access, restricted administration and secret rotation. Keep credentials outside source control and images/datasets outside Git; secret mechanism/provider is undecided. Evaluate encryption at rest, key ownership and transport certificates against deployment choice. No external processing without owner approval and a reviewed data-flow/legal basis.

Consent precedes capture; explain AI approximation, purpose, reuse, deletion and optional sharing/storage. Training requires separate explicit consent and appropriate licences; service consent does not grant training rights. Retention duration, deletion maximum, consent-record content, photo backup exclusions, incident response and Indian legal obligations need owner/legal review; this document does not enact a new policy. PRD already requires minimisation, no default face profiles and private image access.

The lifecycle inventory must include tablet/browser persistence and traces, uploads in transit, worker scratch files, queues, caches, thumbnails, exported diagnostic artefacts and any approved provider processing. Verify every copy's access, retention and erasure boundary; a local delete cannot certify a remote provider's deletion. Disable unnecessary capture traces in customer workflows and exclude personal data from CI artefacts. Public catalogue/documentation lookup does not authorise hosted inference or image upload.

Proposed security tests: cross-tenant/session object access, expired/stolen token handling, role bypass, malicious/oversized/decompression-bomb uploads, SSRF/path traversal, race/duplicate submission, queue exhaustion, error/log redaction, credential scanning, dependency review, encrypted transport/storage configuration and close/expiry/crash/backup erasure verification. Use synthetic/consented fixtures only after approval. No security test has been run against an application because none is implemented.

## Maintenance and decision record proposal

Before retaining an experiment in the product, record the requirement IDs, evidence, alternatives, decision owner/date, accepted risks, dependency/version support, migration and rollback plan. Keep unapproved recommendations explicitly pending. Review engine adapters with the same contract suite so replacement reveals changed support limits, lifecycle behaviour and quality rather than silently changing the customer promise.

Maintain a small debt register for deliberate temporary shortcuts, their exposure, owner and expiry/revisit gate. Future build/dependency pinning, vulnerability checks, migrations and CI must follow an approved stack; no empty pipeline or speculative package set is needed for this documentation stage. Schema/protocol evolution needs compatibility rules before multiple deployed stores depend on it.

## Decisions and evidence gates

Owner approval is required for permanent stack, significant architecture, deployment/external service, security/privacy policies, paid resources, major installs/downloads, implementation scope and Git mutations. Decide supported capture/style/adult scope, measurable identity/textile thresholds, budget/concurrency/network envelope and retention before relevant experiments or implementation. Do not resolve a conflict by majority vote: document evidence, rejected alternatives and remaining uncertainty in a later approved ADR.

The experimental harness may use disposable adapters/configuration and approved fixtures. Keeping that harness, its stack or its storage design in the product requires a new architecture review. Research → evidence review → architecture approval → small implementation increments → measured optimisation is the proposed sequence; the [research plan](RESEARCH_PLAN.md) defines gates and resource estimates.
