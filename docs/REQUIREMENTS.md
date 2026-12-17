# Requirements baseline and unresolved decisions

## Authority and interpretation

The complete [PRD](PRD.md), version 1.0, is the primary product source. The supplied engineering assignment (sections 1–15) adds process and foundation deliverables. The owner has approved requirements clarification, public-source research and detailed AI experiment design/documentation; this does not approve collection, execution, an architecture, technology stack, changed security/privacy policy or product implementation. Follow [AGENTS.md](../AGENTS.md) and [ENGINEERING_WORKFLOW.md](ENGINEERING_WORKFLOW.md) for every future task and subagent.

This document analyses the existing baseline without changing the PRD. A proposed target remains proposed until the product owner resolves it and evidence validates it. No product requirement, model suitability, latency, quality, security, privacy or commercial-readiness criterion has passed merely because it is documented here. The product owner retains major decisions. Conflicts and missing limits are recorded below instead of silently resolved.

Source shorthand: `P§n` is PRD section n; `P-A/B/C` are its appendices; `E§n` is the supplied engineering assignment. Requirement identifiers below support traceability; they do not add product scope.

## Requirement status and verification

| Status | Meaning |
|---|---|
| Baseline requirement | Explicit PRD obligation; implementation and evidence remain pending. |
| Proposed planning target | Explicitly provisional target/assumption in PRD; owner agreement and empirical validation remain pending. |
| Future scope | Recorded future capability; excluded from initial mandatory implementation. |
| Open decision | Missing information or unresolved interpretation; dependent work must not assume a binding answer. |
| Documented control | Workflow requirement recorded in documentation; execution must be evidenced per task. |
| Executed check | A specifically recorded inspection/test actually ran with a result and scope; no implied broader pass. |

All product verification in this document is **proposed and pending**. Current evidence is limited to documentation/source inspections reported in [PROGRESS.md](PROGRESS.md), [ASSESSMENT.md](ASSESSMENT.md) and [TRACEABILITY.md](TRACEABILITY.md). Future records must link requirement → approved decision/interface → implementation → test/evaluation → result, with conditions, failures and remaining dependencies.

Roadmap phases refer to P§24: R1 research/feasibility; R2 AI proof of concept; R3 quality/performance; R4 production-grade prototype; R5 retail pilot; R6 commercial deployment. Phase assignment below is a proposed verification/dependency ordering; it does not redefine PRD priority. Pilot authentication and observability dependencies are called out explicitly.

## Functional requirements

| ID / PRD priority | Requirement | Proposed phase | Dependencies / prerequisite decisions | Proposed verification (pending) |
|---|---|---|---|---|
| FR-01 Mandatory | Capture customer photograph with adequate lighting, visible full body and face, natural standing pose, sufficient resolution and minimal blur/obstruction. | R2 input experiment; R4 tablet integration | FR-03; DQ-01; OQ-04/05/13; capture consent and temporary handling | Consented capture/recapture cases; inspect guidance and unsuitable-input rejection; verify original input is protected. |
| FR-02 Mandatory | Capture undraped saree on the spot without requiring catalogue assets, a model/mannequin, prior garment-image preparation or a manual 3D model. System-side preprocessing remains an open technical approach. | R1 feasibility definition; R2 demonstration; R4 capture flow | DQ-02; OQ-03; region coverage and uncertainty rules | Store-style capture trials with varied borders/pallu/motifs; missing-region tests; prove input provenance and no hidden catalogue prerequisite. |
| FR-03 Mandatory | Obtain informed consent before capture and explain processing; support relevant optional choices. | R2 before consented data; R4 flow | PV-01–05; OQ-05/07/09; lawful consent scope and record design | Observe ordered flow; attempt capture without consent; inspect consent record, withdrawal/session-end and optional refusal cases. |
| FR-04 Mandatory | Accept garment material and relevant metadata; support optional body/draping information without judging or beautifying. | R2 experiment; R4 UI/API | DQ-03/04; OQ-04/06; valid schemas and unknown-value handling | Exercise supported materials and optional/missing metadata; compare material influence; verify optional fields do not become mandatory. |
| FR-05 Mandatory | Validate customer and fabric image quality; request recapture or communicate uncertainty. | R2 validation experiment; R4 integration | FR-01/02; OQ-03/11/12; upload/resource limits | Valid/invalid/corrupt/oversized/obstructed/missing-region cases; show understandable recapture, no misleading accepted output. |
| FR-06 Mandatory | Estimate pose and geometry where feasible, preserving body and pose without claiming exact fit. | R1 research; R2 experiment | FR-05; DQ-04; quality rubric and supported-input definition | Inspect pose/body consistency across consented representative data; record concealed-region uncertainty and failures. |
| FR-07 Mandatory | Analyse visible saree regions and distinguish known from missing design information. | R1 research; R2 experiment | FR-02/05; OQ-03/11; coverage labels | Region-level border/pallu/motif/colour review; incomplete-coverage cases; ensure no invented verified detail. |
| FR-08 Mandatory | Generate a photorealistic try-on with plausible draping, material behaviour, anatomy, lighting and original background by default. | R2 demonstration; R3 benchmark; R4 integration | FR-04–07/09/10/13; one owner-confirmed initial drape; quality gates | Reproducible held-out evaluation with automated and independent human review; inspect realism, drape, anatomy, lighting/background and material cases. |
| FR-09 Mandatory | Preserve identity, skin tone, natural features and proportions; no automatic beauty changes. | R1 research; R2/R3 evaluation | FR-01/05/06; NQ-01–03; consented evaluation data | Identity and natural appearance review with subgroup analysis; compare original facial/body details; reject unsupported transformations. |
| FR-10 Mandatory | Preserve visible saree design and textile behaviour; plausible fold deformation without redesign. | R1 research; R2/R3 evaluation | FR-02/04/07; NQ-04/05; OQ-03/11 | Compare visible colour, border, pallu, embroidery, zari, motifs and texture against input/reference; mark uncertain regions; no generic replacement. |
| FR-11 Mandatory | Display the result, identify AI-assisted visualisation and support zoom without invented textile detail. Portrait orientation and one primary image are proposed output parameters, pending confirmation. | R2 output; R4 tablet integration | FR-08–10/13; OQ-12/13; validated output formats | Inspect rendering, labelling, zoom and original-background default; compare transfer completion with actually visible result timestamp. |
| FR-12 Mandatory | Support multiple trials with securely reused session-specific preprocessing. | R2 reuse feasibility; R4 integrated sessions | FR-03/14; tenant/session isolation; bounded cache and invalidation decisions | Same-session reuse and cross-session isolation; changed-input/version invalidation; end-session/deletion tests for cached artefacts. |
| FR-13 Mandatory | Handle invalid inputs, low-quality outputs, generation/network/resource failures, timeout and duplicate requests clearly. | R2 failure documentation; R4 integration; R5 hardening | NQ-08/09; PF-03; SEC-02/04; policy limits unresolved | Inject failure cases; check bounded retry/recapture/cancellation, no indefinite loading, no corrupt display, resource release and privacy-safe diagnostics. |
| FR-14 Mandatory | Delete temporary customer data according to approved lifecycle and verify deletion. | Before real personal data in R2; R4 automation; R5 evidence | FR-03/12; PV-02/03; DQ-05; OQ-07 | Inspect all originals, previews, derived masks/embeddings, temporary files, caches, replicas and any approved backup path; verify expiry/session termination and record privacy-safe evidence. |
| FR-15 Pilot | Authenticate retail personnel. PRD security also requires authenticated requests and authorisation. | R4 before shared or real-customer exposure; R5 pilot acceptance | SEC-01/03; OQ-08; owner-approved phase interpretation | Unauthenticated/unauthorised, role, revoked session and cross-store tests; isolated synthetic feasibility conditions documented separately. |
| FR-16 Pilot | Monitor performance and operation without exposing personal information. | R2 measurement harness; R4 telemetry; R5 monitoring | PF-01/02/04; SEC-05; no-image logging design | Check stage/total timings, percentiles, resources, queues, failures and store usage; inspect logs/dashboards for sensitive data. |
| FR-17 Future | Compare previews. | Future after initial validation; phase uncommitted | FR-11/12/14; owner scope decision | Future usability, session isolation and lifecycle cases; no implementation claimed. |
| FR-18 Future | Add draping styles beyond one initial standard style. | Future after initial style validation | FR-08/10; OQ-04; new licensed representative data and evaluation | Separate style-specific drape, fidelity and resource evaluation; no assumed inherited pass. |
| FR-19 Future | Inventory integration. | Future; phase uncommitted | Approved external integration, data contract, tenant access and ownership | Future contract, isolation, failure and reconciliation tests; no external connection authorised now. |
| FR-20 Future | Consent-based sharing. | Future; phase uncommitted | Separate explicit consent, recipient/access/expiry and retention policy approval | Future refusal, authorised sharing, revocation/access/expiry and deletion tests; no public photo links. |

## Non-functional and system requirements

| ID | Baseline / constraint | Sources | Proposed verification (pending) |
|---|---|---|---|
| NQ-01 | Preserve actual facial structure, visible marks, age features, hairstyle, expression where feasible and skin tone; investigate protected regions/original-pixel blending without preselecting an approach. | P§7.1–7.3, A | Original/output review plus automated supporting metrics; document failure cases and subgroup consistency. |
| NQ-02 | No automatic lightening/darkening, face slimming, eye enlargement, wrinkle removal, makeup, age/hair changes, jewellery or beauty filters without instruction. | P§7.3, 17 | Explicit forbidden-transformation review; no appearance-enhancement scoring objective. |
| NQ-03 | Preserve body proportions and pose where feasible; concealed geometry is estimated, never an exact fit/measurement guarantee. | P§6.4, 7.4/7.8, 17 | Body/anatomy review with uncertainty disclosure and user comprehension checks. |
| NQ-04 | Preserve visible textile design, colour, border width/continuity, pallu, motifs, embroidery, zari and texture; no fabricated verified details. | P§6.2, 7.5, 27 | Region/feature-level garment comparisons with human review and actual worn references where available. |
| NQ-05 | Material-aware, physically plausible draping with wrap, pleats, pallu, shoulder placement, gravity, overlap and available dimensions. | P§7.6–7.8 | Material/style rubric; separate silk/cotton/chiffon/organza/georgette and other supported-material cases. |
| NQ-06 | Preserve original background by default; match lighting, perspective, sharpness and reflections; show a natural camera photograph. | P§7.1/7.9, 8 | Background/lighting comparisons; independent photorealism review. |
| NQ-07 | Modular boundaries for client, API, backend, replaceable AI engine, sessions, processing, storage, security and observability; choose architecture after feasibility. | P§11, 26; E§7/8/11 | Review approved interfaces/ADRs and replacement contract; require evidence justifying complexity/dependencies. |
| NQ-08 | Bound GPU concurrency/queues, VRAM/RAM, decoded image size, copies, caches, storage and temporary resources; handle OOM, worker recovery and leak prevention. Numeric limits are unresolved. | P§12/14/18 | Load/stress/soak/resource-exhaustion tests and resource accounting under recorded hardware/workloads. |
| NQ-09 | HTTPS, bounded timeouts, progress, cancellation, controlled retry, duplicate prevention, interruption recovery and reliable delivery; connectivity assumptions must be validated. | P§13/18 | Network interruption, duplicate/cancel/timeout/retry tests with clear states and resource cleanup. |
| NQ-10 | Independent sessions, store isolation, quotas/rate limits/backpressure; scale from one request toward multiple tablets/stores based on measured load. | P§14 | Cross-session/store tests and approved-concurrency load tests; horizontal scaling is considered only when justified. |
| NQ-11 | Reproducible environments/experiments, maintainable modular code, justified dependencies, reviewed AI-generated code, rollback and documented limitations. | P§20/21/26; E§11/13 | Future reproduction, review, dependency/licence, rollback and documentation evidence; no implementation in this task. |
| NQ-12 | Usable in a physical retail tablet workflow; guide captures, communicate uncertainty/errors and aid purchasing confidence without promising fit. | P§2–5, 8, 17, 23/29 | Staff/customer usability and comprehension review in pilot; device/network scope must be agreed. |
| NQ-13 | Evaluate consistency across skin tones, body shapes/sizes, supported ages, facial characteristics, materials and lighting; prevent discriminatory beauty standards and unrelated, sexualised or unauthorised transformations. | P§17/19 | Representative subgroup review with approved coverage and rejection rules; investigate inconsistent or harmful outputs before release. |

## Business requirements

| ID | Requirement / assumption distinction | Sources | Proposed verification (pending) |
|---|---|---|---|
| BR-01 | Help actual customers visualise selected undraped sarees in physical stores and compare further trials conveniently. | P§1–5, 29 | Retail workflow demonstrations and owner-approved pilot study. |
| BR-02 | Eventual commercial operation must be secure, reliable, maintainable and scalable; a successful demo is insufficient. | P§1, 21/27/29; E§1–15 | Phase gates and production-readiness evidence before commercial claims. |
| BR-03 | B2B model, initial deployment scope and related commercial assumptions remain proposed under P-C; pricing, budget, onboarding and cost per trial need owner decisions. | P header, §23/28, C | Owner decision record and measured operational cost; no invented financial target. |
| BR-04 | Measure trials/customer, selection time, satisfaction, physical-trial reduction, conversion, repeat retailer use, cost/trial, infrastructure costs and onboarding time. | P§23 | Pilot measurement plan, consent/privacy review, defined baselines and owner-agreed success criteria. |
| BR-05 | Quality priorities: identity, garment fidelity, photorealism, drape/material, speed, commercial efficiency, in that order. | P-A, §10/27 | Evaluate quality before comparing speed/cost; record tradeoffs rather than lowering essential fidelity for latency. |

## Data requirements

| ID | Requirement | Sources | Proposed verification (pending) |
|---|---|---|---|
| DQ-01 | Customer capture quality requirements are explicit; numeric resolution/blur/pose thresholds are not yet established. | P§6.1 | Capture rubric calibrated on approved representative data with reject/recapture evidence. |
| DQ-02 | Visible fabric coverage must include material features relevant to rendering; minimum coverage and multi-image capture method remain open. | P§6.2, 28 | Coverage experiment and region uncertainty labels; reject/limit unsupported cases. |
| DQ-03 | Garment metadata includes material, drape, dimensions where available, transparency, stiffness/softness and blouse detail; listed materials are candidates. | P§6.3/7.6 | Owner-confirmed supported materials/metadata schema; unknown and optional-value tests. |
| DQ-04 | Height/approximate measurements/body shape/preferences are optional; use for accuracy without beauty judgement. | P§6.4 | Optionality and minimisation checks; purpose-linked access/retention review. |
| DQ-05 | Separate temporary personal data from persistent business records; inventory originals, previews, derived artefacts, consent records, logs and approved backups with purpose/access/lifecycle. | P§12/15/16/22; E§7/9 | Data-flow/lifecycle review and deletion/tenant isolation tests for every approved storage path. |
| DQ-06 | Use consented, properly licensed representative evaluation data separate from training; verify commercial model/dataset licences. | P§19/26; E§6 | Provenance/consent/licence review and leakage checks before use; no dataset/model download authorised now. |
| DQ-07 | Record input/experiment/model/configuration/hardware versions and failure cases for reproducibility without committing photos/secrets/private datasets. | P§20/26; E§9/11 | Reproduction evidence and repository/log inspection; approved data access remains separate. |
| DQ-08 | Initial evaluation proposal: 20 consenting adults, 30 distinct sarees, multiple materials and ≥100 distinct trials with unseen customer/garment combinations. This does not establish supported-age scope or commercial readiness. | P§20, C | Owner-approved protocol, actual consented coverage counts and split independence; no results claimed. |

## Security requirements

| ID | Baseline requirement | Sources | Proposed verification (pending) |
|---|---|---|---|
| SEC-01 | Authentication, role-based access, server-side authorisation, least privilege and restricted infrastructure access. | P§13/15; E§9 | Threat/trust-boundary review, unauthenticated/role/revocation tests; resolve FR-15 phase tension before exposure. |
| SEC-02 | Validate/sanitise requests and uploads; protect against malicious files; enforce bounded resource use, rate limits and abuse prevention. | P§12/15; E§9 | Malicious/corrupt/oversized upload, parser, resource-exhaustion and throttling tests under approved limits. |
| SEC-03 | Enforce tenant/store/session isolation; no unauthorised original, preview, derived-artefact or job access. | P§14/15 | Negative cross-tenant/session access and cache retrieval tests. |
| SEC-04 | Encrypt transit and stored personal data; protect credentials/secrets; never public customer-photo links. | P§13/15; E§9 | Configuration/access review, transport/storage checks and secret/public-access scans. |
| SEC-05 | Privacy-safe audit/diagnostic logs and monitoring; no personal photographs or unnecessary personal information. | P§15/18/22 | Log/dashboard/error-path inspection; audit integrity/access and retention design review. |
| SEC-06 | Threat modelling, dependency vulnerability management and security tests from the beginning; never bypass security for speed. | P§15/21/26; E§9 | Approved threat model and test plan; dependency/licence checks when dependencies are later authorised. |

## Privacy requirements

| ID | Baseline / proposal | Sources | Proposed verification (pending) |
|---|---|---|---|
| PV-01 | Informed consent before capture with processing explanation; minimise collection and restrict access. | P§5/16 | Consent ordering, optionality, comprehension, data-purpose/access inventory. |
| PV-02 | Support session termination and verified automatic deletion. Session-end deletion with a short documented maximum is a proposed policy; duration is unresolved. | P§5/16/28 | Termination/expiry/failure cleanup and complete artefact deletion evidence under an owner-approved lifecycle. |
| PV-03 | Keep appropriate consent records; business-record retention versus photo/preview expiry needs an approved distinction. | P§12/16 | Purpose-specific lifecycle review; inspect records for unnecessary identity/photo retention. |
| PV-04 | Refuse optional storage/sharing without losing core service; no training on customer photos without separate explicit consent; no permanent facial recognition profiles by default. | P§16/25 | Default/refusal/consent isolation tests and data/model access review. |
| PV-05 | Review applicable Indian data protection requirements before commercial deployment; store geography, processing jurisdiction, hosting and age scope need confirmation. | P§16/17; E§9 | Approved legal/privacy review for actual deployment; no claim of compliance from this document. |
| PV-06 | Current foundation work must not send proprietary material, photos or credentials to unapproved external services; external research queries must remain non-sensitive. | Current user data boundary | Tool/task scope inspection and recorded approval before any future external transfer. |

## Performance requirements

| ID | Target / interpretation | Sources | Proposed verification (pending) |
|---|---|---|---|
| PF-01 | Engineer toward 5–7 seconds end to end: valid-input submission until visible tablet image, including upload, validation, queue, preprocessing, inference, postprocessing, transfer and rendering. | P§3/8/10/27/29; E§10 | Client/server stage instrumentation and real visible-image timing under recorded hardware/network/load; inference-only timing is insufficient. |
| PF-02 | Proposed P50 ≤5s, P95 ≤7s, P99 ≤10s and ≥95% successful generations on supported inputs. Definitions, workload, sample size and quality-approved success denominator remain open. | P§10, C | Owner-approved benchmark protocol with percentiles, failure/timeout/rejection counts, eligible-input denominator and reproducible samples. |
| PF-03 | No indefinite loading or uncontrolled resource use; bounded queue/timeouts/retries/cancellation and recovery with numerical limits to be selected from evidence. | P§10/12–14/18 | Timeout, backpressure, OOM, crash and network fault tests; inspect recovered resources and user status. |
| PF-04 | Measure GPU/VRAM, CPU/RAM, transfer, queue, error, availability, latency percentiles and cost per generation/store use without sensitive data. | P§20/22 | Telemetry accuracy checks, resource accounting and privacy review. |
| PF-05 | Illustrative stage budget totals 6.7s (0.5 upload; 0.2 validation; 0.5 human preprocessing; 0.4 saree preprocessing; 0.3 scheduling; 3.8 inference; 0.5 postprocess/validation; 0.5 delivery/display). This allocation is not a measured result and does not establish P50≤5s. | P§10, C | Resolve OQ-01; use measured stage distributions and end-to-end observations rather than summing illustrative values as proof. |

PoC may exceed latency targets if honestly measured and documented; commercial release requires validation. Optimisation candidates in P§10 are research options, not approved model or infrastructure choices. Preserve identity and textile fidelity when assessing speed.

## Acceptance and failure gates

| Gate | Evidence required before claiming the gate passes | Pending blockers / sources |
|---|---|---|
| AG-01 Input and consent | On-the-spot undraped saree and actual customer workflow; consent precedes capture; optional inputs remain optional; unsuitable/missing-region inputs produce guidance or explicit uncertainty. | FR-01–07; OQ-03/05/07; P§5/6/20 |
| AG-02 Quality | Reproducible held-out automated supporting metrics **and human review** of identity, skin tone, proportions, textile/colour/border/pallu, drape/material, anatomy, photorealism and background; documented limitations and rejected outputs. | FR-08–10; NQ-01–06; OQ-04/06/11; P§7/19/20 |
| AG-03 PoC evidence | Material metadata, functional draping, recognisable actual identity and visible design, realistic output, measured latency/GPU/RAM, reproducibility, input validation, secure temporary handling and failures. Proposed cohort sizes do not prove production readiness. | P§20; DQ-06/08; PF-01–05 |
| AG-04 Prototype integration | Tablet/backend/AI interface evidence; sessions and reuse isolated; consent/deletion, input validation, errors, timeouts, cancellation, retry/duplicate handling and measured resources. | P§11–18/24; approved stack/interface decisions required |
| AG-05 Commercial readiness | Functional, AI-quality, load/stress/leak/GPU exhaustion, interrupted-network, security/privacy/deletion, backup/recovery, rollback, usability and real-store pilot evidence; owner-approved supported workload and quality/performance criteria. | P§21; OQ-01/05/07–15; no commercial pass claimed |

Success must mean a quality-approved eligible output, not merely HTTP success or job completion. The benchmark protocol must define supported inputs, eligibility, rejected-input reporting, corrupted/low-quality outputs, timeouts, retries and subgroup strata. Actual worn-saree references are useful where available; capture alignment and evaluator uncertainty must be documented rather than assuming perfect ground truth.

Failure coverage must include poor light/blur/occlusion, missing textile regions, unrecognisable face, skin/body changes, fabricated textile detail, anatomy or boundary errors, wrong material/background, corrupt/oversized/malicious uploads, interrupted delivery, duplicate jobs, timeout, queue saturation, GPU/OOM/worker crash, memory/storage exhaustion, cross-session/store access, failed consent and incomplete deletion. Expected behaviour: clear status; suppress misleading/corrupt output; offer bounded retry/recapture when appropriate; clean up; record privacy-safe diagnostics. Policy limits and retry counts remain unresolved.

## Dependencies and phase gates

1. **R1 foundation and research:** establish product interpretation, questions, threat/data boundaries, licence/resource feasibility and evaluation protocol. Documentation proposals are reviewable outputs, not selection or implementation approval.
2. **R2 AI PoC:** only after required approvals and data/licence/storage/compute prerequisites; evaluate flat-saree feasibility, identity/fidelity and material handling before assuming a model fits. Real personal data requires approved consent, access and deletion handling first.
3. **R3 quality/performance:** compare approved candidates reproducibly; quality gates precede latency/cost ranking; specify workload/network/hardware/concurrency and uncertainty. Failed quality cannot be hidden by successful inference timing.
4. **R4 prototype:** implement only approved, model-independent backend foundations before AI architecture validation; define contracts, sessions, schemas, errors, idempotency, limits and lifecycle before integration. No stack is selected here.
5. **R5 pilot:** authenticate personnel, verify tenant/session/privacy controls and monitor operation; run real-store evaluation with owner-approved supported scope and escalation/recovery arrangements.
6. **R6 commercial:** require AG-05 evidence, legal/privacy review, cost/capacity decisions, rollback/operations readiness and explicit deployment approval.

For every step: check prerequisites, perform one small sequential action, execute relevant inspection/test, record actual result, independently review critical work, then proceed. A failed check stops that step and its dependent steps until root cause, fix and successful recheck are recorded. Never silently skip intermediate steps, failed checks, errors or incomplete work. Independent unaffected work may proceed only when its lack of dependency is recorded.

## Scope boundaries

Initial mandatory product scope covers still-photo customer-to-undraped-saree visualisation, one standard drape, material metadata, quality/consent/temporary-data controls and eventual tablet retail operation. Candidate resolution 1024×1536, portrait, JPEG/WebP/PNG and one primary output are PRD output proposals, not a selected codec or validated device requirement.

Future or excluded initial scope: preview comparison, additional drapes, inventory integration, consent-based sharing, real-time video, AR mirrors, full 3D reconstruction, exact fit guarantees, e-commerce, payments, recommendations, customer mobile apps, permanent customer profiles and training a foundation model from scratch (P§9/25). These exclusions do not authorise unsafe shortcuts in current consent, security, quality or deletion requirements.

Current authorised work is public-source research, requirements clarification, detailed experiment-design documentation and the separately approved H01–H12 synthetic contract harness. That synthetic-only exception authorises no photo/image/model operation. Collection, AI experiment execution, PRD edit, application implementation, package/dependency install, model/dataset download, external connection, paid resource, proprietary/photo/credential transfer, destructive overwrite/deletion, commit/push and deployment remain gated. Future approval checkpoints are governed by AGENTS and the workflow; routine authorised public research/documentation inspections do not need repeated permission.

## Open questions and product-owner decisions

The questions below remain wholly or partly open, owned by the product owner with named specialist input. Experimental answers for OQ-01/03/04/05/12 are recorded below; they do not settle permanent product scope. Recommendations and alternatives appear in [FOUNDATION_PROPOSAL.md](FOUNDATION_PROPOSAL.md), [RESEARCH_PLAN.md](RESEARCH_PLAN.md) and [the detailed experiment plan](../experiments/EXPERIMENT_PLAN.md); proposals are not approvals.

| ID | Owner decision / question | Why it blocks dependent work | Evidence / specialist input required |
|---|---|---|---|
| OQ-01 | What agreed latency interpretation governs initial/commercial gates: 5–7s target, proposed percentile targets and illustrative 6.7s budget? What benchmark workload/sample size applies? | Cannot claim a percentile result or promise SLA from the illustration. | Performance/AI: measured end-to-end distributions, stage contributions and network/hardware conditions. |
| OQ-02 | Which model/warping/identity/material methods, datasets, fine-tuning, GPU and cloud/local approach are feasible and commercially licensed? | Core transformation unvalidated; no technology stack or compute selection. | AI/architecture/licensing: reproducible alternatives and resource/cost evidence. |
| OQ-03 | What minimum fabric coverage and capture method (single/multiple images or guided regions) is acceptable? How are unseen areas rejected or disclosed? | Cannot define supported inputs, FR-02/05/07 success or textile ground truth. | AI/QA/UX: store-style coverage trials and uncertainty evaluation. |
| OQ-04 | Which initial standard drape, materials, sizes/body/pose/capture conditions and other supported boundaries? | No blanket material/style/geometry support claim is justified. | Product/AI/retail: representative cases and practical capture limits. |
| OQ-05 | Is initial service adults only, and what ages/consent/accessibility rules apply later? | Proposed adult cohort does not define product age support or consent law. | Product/privacy/QA: actual users, applicable consent requirements and evaluation strata. |
| OQ-06 | For absent blouse reference, neutral or customer-selected blouse? Which details may be estimated and how labelled? | PRD gives alternatives; selecting a default would be a product decision. | Product/UX/AI: safe presentation, blouse reference availability and textile-versus-estimate distinction. |
| OQ-07 | What exact session definition, inactivity/session-end expiry, maximum retention, deletion verification and exception/backup/consent-record lifecycle? | No real customer data capture without approved secure handling; cache reuse must not outlive allowed data. | Privacy/security/data: lifecycle inventory, deletion limitations and recovery behaviour. |
| OQ-08 | Resolve FR-15 pilot priority against authentication/authorisation and authenticated requests elsewhere. What isolated synthetic PoC is allowed, and which controls precede real data/shared access? | Cannot infer permission for an exposed unauthenticated customer system. | Security/backend: trust boundaries and phased control proposal; owner approval required for policy changes. |
| OQ-09 | Which launch stores, country/states, customer location, processing/hosting jurisdiction and legal review apply? | Indian review is required but applicability cannot be inferred from an unspecified deployment. | Product/privacy: deployment facts and qualified legal review before commercial release. |
| OQ-10 | What budget, cost per generation objective, pricing assumptions, paid-service allowance, storage/compute limits and acceptable operational burden? | Cannot rank commercial feasibility or approve paid compute/downloads. | Product/performance/DevOps: transparent scenarios and actual environment capacity. |
| OQ-11 | What quantitative quality thresholds, human review protocol, unacceptable failure severity, subgroup coverage and supported-input/success denominator? | Neither automated similarity nor ≥95% job completion demonstrates product quality. | AI/QA/responsible AI: owner-reviewed rubric, alignment uncertainty and quality-approved success definitions. |
| OQ-12 | Approve or revise proposed resolution/formats, initial evaluation sizes and success/percentile targets after feasibility evidence. | P-C labels them assumptions; numbers must not become silent contracts. | AI/QA/performance: quality/detail/transfer/resource comparisons. |
| OQ-13 | Which tablet OS/device/camera/browser or app model, store network/offline needs and accessibility conditions? | Capture, output visibility, network budget and backend choice depend on device/site facts. | Product/UX/backend: retail environment and device trials. |
| OQ-14 | Required tablets/store, stores, peak arrival rate, concurrent jobs, queue time, quotas, availability and recovery expectations? | No capacity/SLA, queue bound or scaling claim without a supported workload. | Product/performance/DevOps: load model, measured capacity and recovery tests. |
| OQ-15 | Which business pilot baselines and success criteria, stakeholder roles, onboarding/support and rollout approval gates? | Purchasing confidence, conversion and commercial value need real pilot evidence. | Business/QA/operations: study design and cost/usage measures. |
| OQ-16 | Approve major stack, architecture, dependencies, external services/data transfers, policy changes and later implementation packages at meaningful checkpoints. | Current scope grants documentation only; owner retains significant decisions. | Lead plus independent specialist review: alternatives, risks, costs, dependencies and concrete reviewable proposal. |

No unanswered question is an approval. Record disagreements and evidence gaps; do not select a solution by majority vote or conceal an unverified claim.

## Public-source research clarification

The [joint feasibility review](../research/FEASIBILITY_REVIEW.md#requirements-clarification-proposals) records the earlier research options for OQ-01–16. The subsequent owner answers below supersede its unanswered experimental-scope questions. Remaining decisions and proposals are explicit:

- **OQ-03, owner confirmed:** a single on-the-spot undraped photograph remains the primary commercial objective. Optional guided extra views may be compared experimentally and cannot become a permanent requirement. Minimum observable coverage and unseen-region handling still need evidence and approval.
- **OQ-11:** evaluate exact visible design as source-to-output motif/border/pallu/colour/scale correspondence with physically plausible fold deformation and lighting, not identical shading pixels. This operationalises the existing fidelity obligation without approving a tolerance or weakening it.
- **OQ-04/05, owner confirmed:** begin experiment design with one standard Nivi-style drape, cotton/silk and a small diverse consenting-adult group. These are experimental boundaries, not permanent product limits or collection permission. Detailed sampling and capture conditions are proposed in the capture specification.
- **OQ-06, still open:** proposed experiment preserves an existing compatible blouse/underlayer; approve the actual arrangement before capture. No permanent blouse default is selected.
- **OQ-01/12, owner confirmed:** slower and lower-resolution diagnostics are permitted during research. Commercial 5–7-second E2E and high-quality realism/fidelity remain unchanged. Proposed 576×864 canvases, dataset counts and research thresholds remain proposals; published inference means cannot establish tablet E2E.
- **OQ-07/09/10/11/16, still open:** approve exact consent/retention/deletion, compute location and transfer, budget, rubric and disposable execution scope only after preflight. The [experiment plan](../experiments/EXPERIMENT_PLAN.md#ordered-execution-proposal-and-next-approval-gate) is the next review packet; no collection, installation or spending is inferred.
- **OQ-02/07/09/10/16:** a core permissive licence is not complete component/data clearance. Local, rented-GPU and hosted-model routes have different rights, data-processing, warm-capacity, region, retention and cost dependencies; none has been selected or approved for customer images.

Evidence: [AI ledger](../research/AI_CANDIDATES.md), [rights ledger](../research/LICENSING_REVIEW.md), [performance ledger](../research/PERFORMANCE_COST.md). These are primary-source research findings and conditional estimates, not product test results. Existing acceptance/failure gates remain pending actual approved execution.
