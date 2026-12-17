# AI feasibility research and resource plan

Status: proposed experiments and review gates only; no experiments, model downloads, installs, paid inference, external data transfer or model selection authorised by this document.

The owner subsequently approved detailed experiment design with single-photo primary capture, optional extra-view comparison, experimental Nivi/cotton/silk/consenting adults and slower/lower-resolution diagnostics. The canonical detailed proposal is [EXPERIMENT_PLAN](../experiments/EXPERIMENT_PLAN.md), with capture, evaluation and pipeline/resource specifications. It refines this research agenda without changing the PRD or authorising execution. Exact environment/component rights, data lifecycle and resource route remain prerequisites.
Source: [PRD](PRD.md) §§6–10, 17–21, 24, 28 and appendices. Approved public-source research is now recorded in the [joint feasibility review](../research/FEASIBILITY_REVIEW.md) and its specialist ledgers. Published claims, actual licence text and current list prices have been inspected; no model/data/runtime has been tested locally, no complete commercial pipeline cleared, and no latency/quality or economic target validated. Named approach families remain hypotheses. See the [foundation proposal](FOUNDATION_PROPOSAL.md) for conceptual backend/security boundaries.

## Questions that decide feasibility

Can an actual customer's image plus on-the-spot undraped saree photographs produce recognisable identity, visible textile fidelity and plausible drape without inventing missing product details? What minimum capture coverage is necessary, and when must the system refuse or request recapture? Can quality survive measured optimisation and eventual retail network/concurrency conditions within the commercial 5–7 second target?

Study existing virtual try-on, textile-to-garment reconstruction, human parsing/pose, garment region segmentation, warping, material-conditioned generation, protected-region compositing and inference optimisation. Generic try-on results on already formed garments do not establish flat saree feasibility. Single-view hidden geometry and unseen textile regions create uncertainty; neither confident rendering nor generic image similarity resolves it.

## Evidence collection, before compute

Create a dated candidate ledger from primary papers, official repositories, model cards, dataset cards and licence texts. Record exact revision, release/access date, input/output assumptions, saree-specific evidence, code/weight availability, dependencies, reported hardware and benchmark method, limitations and reproducibility. Report authors' results separately from locally reproduced results. Fetch current technical library documentation with Context7 when a concrete implementation/library question arises; no such research was necessary to write this plan.

For each candidate, separately verify code, weights, dataset and derivative/fine-tuning licences; commercial use, redistribution, access conditions, attribution, restrictions and source-data rights. Missing or ambiguous rights block commercial recommendation. Public availability is not a commercial licence. Record vendor retention/training/data-region terms before proposing any hosted service; do not send customer data for evaluation without approval.

Compare three experiment families: (A) existing garment-conditioned generation as a diagnostic baseline, (B) explicit textile-region mapping/warping plus protected-customer compositing, and (C) material/drape-conditioned hybrid generation. A baseline may establish failure modes rather than meet the PRD. Full 3D simulation/reconstruction or foundation training from scratch remain excluded initial commitments; require separate evidence and approval if proposed later.

Proposed research record fields: hypothesis; requirement IDs; primary source/revision; licence status; approved data/configuration IDs; hardware/network; run commands; outcomes including failures; quality and resource measurements; uncertainty; reviewer; next gate. Preserve source links and retrieval dates when future research is performed. An empty record is pending work, never evidence.

## Reproducible experimental protocol

1. Obtain owner approval of capture envelope, initial one-style scope, participant/age scope, consent, data handling, compute/storage ceiling and experiment plan. PRD's 20 adults, 30 sarees and ≥100 trials are proposed evaluation targets, not permission to collect data.
2. Prepare consented, properly licensed evaluation data spanning skin tones, body shapes/sizes, materials, motifs, borders/pallu, illumination and capture difficulty. Record inclusion/exclusion, provenance and uncertainty. Do not collect real customers until approved handling exists.
3. Separate training/adaptation, tuning/validation and locked holdout data. Split by participant and garment identity where the question requires generalisation; include unseen customer/garment combinations. Report overlap and leakage checks; do not tune on the holdout.
4. Capture actual worn-saree references where consent, permissions and logistics allow. Document pose, lighting, blouse and drape mismatches; references may be imperfect and do not establish exact physical fit. If unavailable, disclose weaker evidence and do not claim equivalent ground truth.
5. Build a fixed trial manifest with opaque sample IDs, capture metadata, allowed views, dimensions/style/material labels and uncertain regions. Store photos privately outside Git. A manifest ID must not expose participant identity.
6. Freeze candidate revision, environment lock/configuration, hardware/driver/runtime details, preprocessing, seed where supported, inference settings, safety/quality checks and all excluded inputs. Log commands/config hashes without secrets/photos. Record nondeterminism and repeatability limits.
7. Run a small approved smoke set first. Stop for licence failure, privacy exposure, identity substitution, invented visible textile details, repeated OOM or storage ceiling breach; record failures and corrective proposal before expanding.
8. Run the declared evaluation matrix, counting attempts, recaptures, unsupported cases, infrastructure failures and quality rejections. Predeclare repeat count and sample sizes for percentile/subgroup confidence; exact values await workload/budget approval.
9. Use blinded human review with a written rubric and multiple reviewers; record disagreement/adjudication. Seek customer recognition/confidence when consent permits. Automated checks complement review and cannot certify identity or textile fidelity alone.
10. Compare ablations and uncertainty, not only showcase examples. Publish privacy-safe aggregates, versioned run manifests, limitations, failure taxonomy and rerun instructions. Owner and independent reviewer assess the next gate.

## Experiment matrix and acceptance design

| Experiment | Controls / variations | Measurements and decision |
|---|---|---|
| Capture sufficiency | Single flat view versus approved added border/pallu views; incomplete coverage | Region fidelity/recapture burden; define minimum viable capture and explicit unknown regions |
| Identity protection | Protected original face/background versus regenerated/composited candidates | Human recognition, skin tone/marks/age/expression consistency and blend artefacts; reject beautification |
| Textile preservation | Fine motifs, repeated prints, wide/narrow borders, pallu and sheen/transparency | Visible region correspondence, colour under controlled lighting, pattern scale/continuity; count fabricated/omitted details |
| Pose/body consistency | Supported body/pose strata, occlusion and existing clothes | Natural proportions, hands/anatomy, boundaries, drape plausibility; never infer exact measurement/fit |
| Material/style conditioning | Same input with appropriate material metadata; one approved style | Material-sensitive folds/transparency without redesign; style correctness and metadata influence |
| Preprocessing/geometry | Parsing/pose/warping alternatives and failure inputs | Quality propagation, input rejection, preprocessing time and memory; define support envelope |
| Reuse across trials | Cold first trial versus same-session subsequent sarees; invalidation/close | Quality equivalence, saved time, resource use, cross-session leakage and verified erasure |
| Optimisation ablations | Candidate precision/steps/encoding/warm-up/caching changes, one at a time | Quality versus end-to-end/resource/cost changes; lower cost never overrides identity/textile gates |
| Reliability/load | Interruptions, cancellation, duplicates, crash/OOM, queue limits; approved concurrency | Recovery, bounded rejection, no stale result delivery, leak growth and deletion; no uncontrolled stress on this laptop |

Owner must approve quantitative quality thresholds and severity rules before candidate ranking. Propose per-dimension identity, skin/body, textile, drape/material, anatomy, background and photorealism scores plus critical-failure counts. Keep critical failures visible rather than averaging them away. Colour/pattern/identity metric choices require research and validated interpretation; do not invent a universal score threshold.

Define both eligible-input completion rate and quality-approved-output rate with explicit denominators. Report rejection/recapture and all attempted cases separately so support-envelope narrowing cannot inflate success. The PRD's proposed ≥95% success and P50≤5/P95≤7/P99≤10 seconds need owner-approved definitions, sufficient samples, confidence/uncertainty and declared network/hardware/load. A 6.7-second illustrative stage budget proves neither the percentile targets nor feasibility.

Time from valid-input submission to visible tablet image, including upload, validation, queue, customer/saree preprocessing, inference, postprocessing, transfer and render. Instrument client/server clocks or correlation sufficiently to avoid double-counting; capture cold/warm runs, first/repeated trials, device/network variation and supported concurrency. Report inference-only time separately. PoC may exceed latency; commercial readiness requires the agreed end-to-end evidence.

## Initial technical risk register

Likelihood is unknown without experiments; priority reflects impact on PRD, not a measured probability. Owners below are proposed responsibilities.

| ID / priority | Risk and trigger | Proposed mitigation / evidence | Responsible review |
|---|---|---|---|
| R-AI-01 Critical | Flat saree lacks shape/coverage required by available approaches | Capture ablations, baseline failure catalogue; refuse unsupported coverage rather than invent | AI + product |
| R-AI-02 Critical | Identity/body/textile changes despite plausible photo | Protected-region and fidelity tests, critical-failure gates, human review | AI + QA |
| R-AI-03 High | Quality attainable only beyond speed/cost envelope | Full latency/resource/cost curves; preserve hierarchy; reconsider deployment/business feasibility with owner | Performance + product |
| R-AI-04 Critical | Model/dataset commercial rights unclear | Separate code/weight/data rights ledger; legal/owner review before use | AI + legal/owner |
| R-DATA-01 High | Small/biased set or reference mismatch hides failures | Stratified holdout, provenance, subgroup uncertainty and reference quality disclosure | Data + QA |
| R-SEC-01 Critical | Customer image/derived cache leaks or deletion fails | Scoped private storage, lifecycle/race/expiry/crash tests, erasure evidence | Security + backend |
| R-SEC-02 High | Hostile uploads or unbounded work exhaust resources | Safe decode/admission bounds, malicious fixture tests, isolation, queue/disk quotas | Security + performance |
| R-ARCH-01 High | Stack/worker choice commits before AI contract known | Replaceable conceptual interface; isolate disposable experiment; evidence then ADR | Architecture |
| R-OPS-01 High | Network outage, duplicate retry or crash leaves stale jobs/results | Idempotency, bounded retry/cancellation, reconciliation, visibility checks | Backend + QA |
| R-HW-01 High | Laptop insufficient for selected experiment or disk fills | Preflight measured peak resources/storage; approved alternate compute only if needed | Performance + owner |
| R-BIZ-01 High | Retail capture burden, cost or confidence fails practical use | Pilot capture/time/cost/customer evidence after technical gates | Product + pilot lead |
| R-POL-01 High | Undefined age, retention, jurisdiction or auth scope blocks safe trial | Owner/legal decisions before collection or exposed implementation | Product + security |

## Resource and cost estimates: formulas, not benchmarks

Verified inventory supplied by the Phase 1 assessment: Intel Core 5 120U, 10 cores/12 threads; approximately 16 GiB RAM with approximately 3.93 GiB free at observation; Intel integrated graphics with no verified dedicated VRAM; C: free 39,413,862,400 bytes (about 36.71 GiB). Availability is transient; recheck immediately before any approved install/run. Installed tooling is not evidence of AI capability. No model has been benchmarked and no minimum GPU or latency capability is established.

Let `D` be download archives, `X` peak extracted weights/data, `C` retained model/runtime caches, `E` environment/toolchain footprint, `K` checkpoint/output copies, `T` approved private trial data plus derivatives, `O` logs/temp/build overhead, and `S` owner-approved OS/project safety reserve. Peak additional disk requirement is `D + X + C + E + K + T + O + S`, less only verified nonoverlapping/shared bytes. Download/extraction/caches can coexist. Published weight-file size metadata has now been inspected in PERFORMANCE_COST.md; actual payloads and the complete required artifact/environment/cache/data working set, peak storage and safety reserve remain unverified. Approve a download only after that full preflight fits the rechecked available space.

Estimate trial data as `participants × customer views × encoded image bytes + garments × garment views × encoded bytes + trials × (output bytes + masks/derivatives/temporary copies)` and multiply backup/copy factors only where explicitly permitted. Count decoder working buffers separately: `width × height × channels × bytes-per-channel × simultaneous buffers × concurrent jobs`, plus model weights, activations, runtime and process overhead. Compressed image size does not bound decoded RAM. Integrated/shared graphics memory is not verified dedicated VRAM capacity.

For each candidate record peak system RAM/VRAM, sustained/peak disk, load/warm-up time, process count, queue depth, CPU/GPU utilisation, energy/thermal behaviour where measurable and memory growth across repeated/failed/cancelled trials. Concurrency derives from measured working set and safety margin, never nominal GPU branding. This laptop may support documentation/control work; suitability for any chosen generation experiment remains unknown.

Estimate cost per accepted preview as `(allocated compute cost + storage cost + egress cost + service fees + allocated operations cost) / quality-approved previews`, where compute cost includes billed running/idle/warm time multiplied by the applicable rate without double-counting. Show attempt/retry/recapture rates separately. Add local hardware amortisation/support/energy for local alternatives. Current public list prices and conditional scenarios are in [PERFORMANCE_COST](../research/PERFORMANCE_COST.md); spending limit, selected region/provider, utilisation, quality acceptance and project budget remain unknown. Requote before approval. No paid/cloud compute is approved.

## Research findings and next experimental prerequisites

The approved paper/repository/card/licence/pricing review narrows the original hypotheses without closing a product acceptance gate. The [AI ledger](../research/AI_CANDIDATES.md#bounded-candidate-ledger) records eight comparison rows; the [rights ledger](../research/LICENSING_REVIEW.md#candidate-and-component-ledger) distinguishes code, weights, parser/base/data and service terms. Saree-labelled worn-cloth extraction is not an undraped-input test. Maskless generation does not establish parser-free execution. Fast model means, larger displayed images and core permissive licences do not establish full-pipeline speed, detail or commercial clearance.

Before proposing any download or executable experiment, complete the capture/evaluation specification and exact component-rights plan in [the next gate](../research/FEASIBILITY_REVIEW.md#proposed-next-feasibility-work-and-approval-gate). Then select a bounded experimental hypothesis (not a permanent stack), obtain approved data/consent/lifecycle handling, freeze manifests/revisions, estimate complete peak storage/RAM/VRAM and costs, specify cleanup/run/time caps and seek explicit owner approval. No experiment has started. The five [EX-AI tests](../research/AI_CANDIDATES.md#falsifiable-experiments-proposed-for-the-next-approval-gate) refine the existing matrix; they do not replace its quality or failure rules.

## Roadmap and approval gates

| Gate / PRD phase | Required evidence | Owner decision before moving on |
|---|---|---|
| Research and feasibility / 1 | Candidate/rights ledger, capture uncertainty, approved evaluation rubric/data protocol, compute/storage estimates and first falsifiable hypotheses | Experiment scope, data/consent, installs/downloads, compute/budget and external processing if any |
| AI PoC / 2 | Reproducible actual customer + flat saree generation, failure catalogue, licence eligibility, measured resources; disposable harness clearly labelled | Whether evidence supports continued investment; no automatic product architecture adoption |
| Quality/performance / 3 | Locked holdout and human assessment, subgroup limitations, stage/end-to-end distributions, quality-preserving optimisation and costs | Supported envelope and thresholds; architecture/placement/resource design approval |
| Production-grade prototype / 4 | Approved architecture, tablet/backend integration, auth/isolation, verified deletion, bounded jobs, reliability/security tests, reproducible build/rollback | Explicit small implementation scopes; prototype acceptance and pilot readiness |
| Retail pilot / 5 | Consented operational trials, usability, capture burden, outages/load, customer confidence, business and privacy evidence | Supported store/concurrency scale, unresolved risks and policy/legal sign-off |
| Commercial deployment / 6 | PRD §21 full functional, quality, load/stress/leak/OOM, network/security/privacy, backup/recovery and rollback evidence | Deployment and production policies/resources; monitoring/support ownership |

Independent review must challenge whether a candidate really supports undraped sarees, whether quality gates disguise rejected inputs, whether a fast demo represents retail conditions and whether licence/data handling permit the proposed use. Record disagreements and missing evidence; do not vote a model/stack into feasibility. The next authorised work is owner review of this proposal and the consolidated Phase 1 documents; significant implementation remains gated.

Review failure outcomes explicitly: infeasible under approved capture/quality constraints; feasible quality but excessive compute/latency/cost; potentially feasible but licence/data gaps; or sufficient bounded evidence for the next experiment. “Unknown” remains a valid outcome. Only the owner can approve a consequential scope/requirement change; preserve the existing PRD while proposing it.
