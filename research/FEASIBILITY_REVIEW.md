# Joint feasibility research decision brief

Research snapshot: 2026-12-06, Asia/Calcutta. Owner-approved public-source research and requirements clarification; **no implementation, installation, model/data download, paid inference or customer-data collection**. The [original PRD](../docs/PRD.md) is unchanged. This brief integrates independent AI, licensing and performance investigations; its recommendations require owner review, not automatic adoption.

Subsequent owner answers and the detailed protocol are now recorded in [EXPERIMENT_PLAN](../experiments/EXPERIMENT_PLAN.md) and [requirements clarification](../docs/REQUIREMENTS.md#public-source-research-clarification). Its single-photo primary, optional extra-view, Nivi/cotton/silk/adult and diagnostic-scope decisions supersede this snapshot's unanswered experimental-scope questions. Execution, retention, compute, numerical gates and permanent architecture remain unapproved.

## Decision summary

**No reviewed source establishes all seven core requirements together. This is an evidence gap, not a proof that the product is impossible.** There are useful photographic garment-transfer models, faster research methods and saree-specific studies. The decisive unvalidated task is reconstructing the ordered drape of an unstitched saree from its store photographs while preserving the observed design and the actual customer, then delivering a quality-approved result within the full retail time/cost envelope.

Do not select a production model or backend stack yet. Compare a rights-eligible diagnostic baseline with an explicit textile-correspondence/hybrid approach after capture, evaluation and component-rights decisions. An attractive demo or a core Apache/MIT label cannot close these gates.

Detailed evidence, revisions and source-access limits: [AI candidates](AI_CANDIDATES.md), [licensing](LICENSING_REVIEW.md), [performance and costs](PERFORMANCE_COST.md). `Published` means reported by the source, `estimate` means conditional arithmetic, and `hypothesis` means unvalidated proposed engineering. **No generation benchmark was measured locally.**

## Joint requirement evidence

| Core requirement | Published evidence and remaining gap | Necessary falsifiable evidence |
|---|---|---|
| Store photograph of undraped saree | FASHN accepts conventional flat-lay garments; that does not demonstrate a long unstitched textile. BD-VITON has sarees, but its inputs are extracted from already-worn retailer photos. | Compare overall capture with guided border/pallu/detail coverage; verify actual input provenance and unsupported-region handling. |
| Actual customer identity and proportions | Related models target person preservation; this is not an invariant or proof against reshaping. FASHN acknowledges body-shape imperfections. | Original/output review of face, skin, marks, observable proportions, hands and protected-region blending across held-out people. |
| Exact visible textile design | Correspondence/refinement research improves detail; no reviewed result guarantees saree motif scale, border order/width and pallu continuity. | Region-level design correspondence, directional motifs and fine text/embroidery cases, rejection of invented or substituted details. |
| Physically plausible drape/material | Saree-specific overlays/adaptation exist; visual plausibility is different from verified fold order, layering and material response. | One named drape, ordered pleat/pallu/border checks, contrasting materials and correct-versus-mismatched metadata tests. |
| Natural photographic realism | Related models publish convincing garment synthesis, but showcase quality does not establish representative customer/body/material performance. | Blinded human review plus supporting metrics and failure/subgroup reporting; no beauty changes or misleading pasted boundaries. |
| 5–7 seconds end to end | Model-level timings can fall below seven seconds under particular conditions; full retail timing and quality-qualified P95 are not established. | Valid submission through visibly rendered image, with all stages, first/repeat trials, cold/warm operation, declared network and supported load. |
| Commercial rights and viable cost | Some core licences are permissive, some weights/code explicitly noncommercial, others have unresolved component/data lineage. Rental/API prices are available; accepted-output cost is not measured. | Exact artifact/rights inventory, qualified review, approved data/processor scope and actual fully allocated cost per quality-approved preview. |

Primary anchors: [FASHN card](https://huggingface.co/fashn-ai/fashn-vton-1.5), [BD-VITON v1 §III](https://arxiv.org/html/2603.07291v1), [STAR-VTON v3](https://arxiv.org/html/2607.11233v3). The specialist ledgers give the claim-specific sources and limits. Every row remains unpassed for this product; partial published evidence is not a combined acceptance result.

## Candidate and commercial gates

| Candidate route | Why retain it in the investigation | Current gate / interpretation |
|---|---|---|
| FASHN VTON v1.5 self-hosted | Practical flat-lay/person diagnostic and pixel-space synthesis; published native 576×864, approximate five-second H100 claim. | Actual core Apache terms and author weight statement do not clear the default parser. The [parser licence](https://github.com/fashn-AI/fashn-human-parser/blob/f2771f2fb8655349e87e2869bbde7ace0bd06f2c/LICENSE) inherits [NVIDIA SegFormer restrictions](https://github.com/NVlabs/SegFormer/blob/65fa8cfa9b52b6ee7e8897a98705abf8570f9e32/LICENSE); default initialization uses it. Rights or a reviewed replacement and revalidation are prerequisites. |
| CatVTON, IDM-VTON, OOTDiffusion | Related compact/detail-oriented garment baselines and useful published comparisons. | Inspected IDM/OOT text and Cat author weight terms contain noncommercial restrictions. An unpaid product PoC is not automatically eligible research. No retail deployment recommendation from these terms. |
| Leffa | Learned correspondence/detail-preservation comparator; actual MIT code and author MIT card. | Released try-on checkpoints reference VITON-HD/DressCode training and additional components. Checkpoint-specific downstream review remains open; dataset restrictions are not an automatic legal conclusion about every weight/output. |
| STAR-VTON / VAR-VTON | Recent structure/detail separation and fast reported inference suggest a useful architecture hypothesis. | Full code/weight release, licence chain, peak resources and saree support were not verified. Paper availability is not an executable commercially licensed package. |
| Saree-specific BD-VITON, SareeTry and community FASHN adaptation | Evidence that cultural clothing/topology deserves separate data and evaluation. | Worn-cloth extraction, abstract-only access or small/overfit author trials limit applicability. No inspected result establishes the complete product or cleared dataset. |
| Hosted FASHN service | Separate commercial contract route that can be evaluated without assuming rights to the open package's components. | Different service/models and commercial terms; not proof of the open model or saree fidelity. External processing, exact endpoint, budget, consent/processor terms, region and deletion need separate approval. No API was called. |

This is a research shortlist, not a purchasing decision or legal clearance. Exact pinned licence texts and artifact distinctions are in the [rights ledger](LICENSING_REVIEW.md#candidate-and-component-ledger). Missing provenance is unresolved risk, not proof of illegality. No author/provider was contacted for permission.

## Architecture hypotheses and trade-offs

| Hypothesis, not selected design | Benefit to test | Failure, resource and maintenance trade-off |
|---|---|---|
| Existing garment generator behind a replaceable adapter | Fastest way to expose input/category and fidelity failures if the complete chain is eligible. | Stitched-garment bias, hallucinated patterns, body shifts and no explicit ordered-saree/material control; runtime claim may omit preprocessing. |
| Explicit textile-region mapping plus protected customer regions and constrained blending | Auditable source-to-output design correspondence and controllable border/pallu placement. | Requires estimated drape geometry, occlusion ordering and convincing lighting/transparency; pasted appearance and added latency are risks. No tested implementation exists here. |
| Rights-cleared saree-adapted hybrid | Can combine learned photographic priors with deliberate topology/detail constraints. | Requires adequate paired/synthetic data, commercial rights, leakage controls and training resources; cannot assume a small fine-tune generalises. |
| Hosted commercial endpoint | Different rights/support/operational contract; avoids owning every hosting component. | Recurring unit cost, network/tail exposure, vendor/model changes and processor/deletion boundaries; no saree-specific acceptance evidence. |

Full 3D reconstruction/simulation and foundation training remain outside initial commitments. Material realism can be evaluated visually without claiming physical calibration. Proposed internal geometry is not permission to require customers to provide a mannequin, already-worn reference or manual 3D model.

## Hardware, latency and economics

Published numbers must keep their conditions. FASHN's [card](https://huggingface.co/fashn-ai/fashn-vton-1.5) reports approximately eight GB inference VRAM and five seconds on an H100 at native 576×864; timing protocol/tails are unspecified. Native pixel area is 31.640625% of the proposed 1024×1536 output, an arithmetic comparison that does not imply linear time scaling or detail-preserving upsampling.

The [STAR-VTON v3 authors](https://arxiv.org/html/2607.11233v3) report refined STAR inference of 3.54 seconds on RTX 3090/bf16 at 1024×768 (paper dimensions), averaged over ten images, with fixed text conditions pre-encoded/excluded. This is not the complete tablet path, a P95, or evidence of raw-saree quality. The [CatVTON v2](https://arxiv.org/html/2407.15886v2) A100 comparison and STAR reruns use different protocols; do not combine them into one speed leaderboard.

The [dated laptop assessment](../docs/ASSESSMENT.md#hardware-and-storage) establishes 16 GiB installed RAM, integrated Intel graphics and about 36.71 GiB free disk at observation. It does not establish dedicated inference VRAM, a complete-model storage fit or qualifying local generation performance. Candidate weight-file sizes and complete peak-disk/memory preflight are in the performance ledger; no environment has been installed.

Current public price examples, inspected 2026-12-06: [Modal H100 SXM5](https://modal.com/pricing) GPU time is $0.001192/second, while [Runpod Secure Cloud H100 SXM](https://www.runpod.io/pricing) is $4.39/hour, with different billing/operating models. **Estimate:** hypothetical five GPU-seconds at the Modal rate is $0.00596 before CPU/RAM, cold loading, billed warm tails, storage, networking, retries and support. This is neither a model runtime prediction nor the cost of an accepted retail preview. A retained eight-hour Runpod instance would be $35.12 before other costs; demand determines allocation per preview.

The [performance ledger](PERFORMANCE_COST.md#cost-arithmetic-scenarios-not-benchmark-derived-budgets) separates billable time, idle utilisation, quality acceptance, retry and demand scenarios. Hosted API unit prices are a different cost basis. No inference/business viability result is established until acceptable cost, workload, data handling and quality-success denominator are agreed and measured. Published prices must be refreshed before any spending approval.

For a representative hosted comparison, [FASHN API pricing](https://fashn.ai/pricing) lists $0.075/credit and a $7.50 minimum purchase; [hosted tryon-v1.6](https://docs.fashn.ai/api-reference/tryon-v1-6) consumes one credit per output. The vendor reports approximately 5/8/12–17 seconds for performance/balanced/quality modes and warns that faster mode may reduce quality. These are processing claims, not a tablet P95 or saree-fidelity result. Hosted v1.6 differs from open v1.5. **Estimate:** at hypothetical 80% acceptance of billed outputs, image charges alone are $0.09375 per accepted preview.

The [hosted retention policy](https://docs.fashn.ai/api-overview/data-retention-privacy) retains request records without automatic deletion, schedules default CDN outputs for three-day deletion and gives base64 outputs a 60-minute retrieval window. Availability expiry does not prove erasure of all copies/caches/subprocessors. Compatibility with verified session-end deletion requires owner/provider review; no policy exception or customer-image processing is approved.

## Requirements clarification proposals

All choices below are **open**. This report does not silently select a smaller product, relax exact observed-design fidelity, change privacy policy or redefine the PRD target.

| Decision in plain language | Alternatives and trade-offs | Proposed clarification, pending owner |
|---|---|---|
| How many photos may staff take of the undraped saree? | One overview is simpler; guided overview/border/pallu/details can reveal missing information but add staff time and transfer bytes. Neither option permits inventing unseen details. | Compare both capture protocols before freezing minimum coverage. The question was presented to the owner; an unanswered preference is not approval. |
| What does exact visible design preservation mean in evaluation? | Pixel identity would conflict with changed folds/shading; design correspondence can assess motif content, scale, direction, colour, border and pallu with physical deformation allowed. | Keep the requirement; approve an explicit region-level rubric and critical-error rules. Metrics alone cannot certify the design. |
| Which first drape, materials and blouse handling? | One named drape and a small contrasting material set reduce confounds; broad support requires substantially more rights-cleared data/evidence. Neutral or selected blouse options exist in PRD. | Owner names the initial experimental envelope and unresolved blouse details; do not advertise unsupported styles/materials. |
| Can a diagnostic PoC be slower or lower-resolution? | A native-resolution diagnostic can test topology at lower cost; it cannot validate final textile detail or latency. Full target-resolution testing costs more and may require a different method. | Allow only explicitly labelled diagnostics if approved; retain separate final quality, resolution and 5–7-second gates. |
| Where may future computation/data processing occur? | Local/store compute adds hardware/support; rented GPU adds infrastructure/data controls; hosted model adds service-contract and vendor dependence. | Specify whether external processing is acceptable, then review actual provider/model/region/retention. No external image processing is approved now. |
| What budget and successful-preview cost are acceptable? | Warm workers can reduce cold tails but cost money while demand is low. Per-output APIs simplify unit pricing but quality rejection/retries still cost. | Owner sets a capped experiment budget, desired business cost range and supported demand before compute proposal. Published cents-per-GPU-attempt is not a margin forecast. |
| Whose images can be used, and when must all copies be deleted? | Consented adults/authorised garment photos, synthetic fixtures and publicly listed retail images have different rights and evidence value; public visibility is not consent. | Resolve participant/age/purpose, photographer/garment rights, storage/access, retention, withdrawal/deletion and separate training permission before collection or use. |

Do not mark OQ-01–16 closed just because evidence narrows them. [REQUIREMENTS](../docs/REQUIREMENTS.md#open-questions-and-product-owner-decisions) remains the decision register. This research approval did not approve the proposed percentile targets, dataset sizes, actual capture support, age policy or a model.

## Proposed next feasibility work and approval gate

1. **Capture/evaluation and rights specification, before compute.** Approve the initial drape/material/capture comparison and visual-design/identity rubric; inventory exact proposed model, parser, pose/base/checkpoint and data rights. Draft any author/provider clarification questions for the owner; sending messages is a separate action requiring authorisation.
2. **Data and resource proposal.** Specify a small authorised/consented or suitable synthetic test set, holdout split, original/worn-reference uncertainty and deletion/access handling. Supply exact artifact sizes/revisions, full environment/cache/scratch headroom, GPU/RAM/VRAM assumptions, provider/region if any, dollar/time/run caps and cleanup. Do not substitute model-card size for that preflight.
3. **Separately approved experimental design, then execution.** Use [EX-AI-01–04](AI_CANDIDATES.md#falsifiable-experiments-proposed-for-the-next-approval-gate) to test coverage, saree topology, identity/body and textile/material fidelity. A diagnostic generator, explicit mapping or hybrid is not selected here. Stop on critical fidelity/privacy/licence or resource failures and investigate before expansion.
4. **Joint timing/cost only with quality controls.** Use EX-AI-05 and the performance protocol to measure all stages, first/repeat and cold/warm cohorts, declared network/load, failures and accepted-output cost. Optimisation follows a measured quality baseline, not the reverse.
5. **Independent adjudication.** Decide whether evidence supports a further bounded experiment, identifies a capture/quality/latency/cost conflict, or remains commercially blocked/unknown. Consequential scope changes and permanent architecture return to the owner.

The next gate is the owner's **capture/evaluation scope and rights-route decision** using the alternatives above. This report already supplies the proposed tests and rights-clearance work; no separate approval is needed merely to explain them. The owner's decisions are needed to finish an exact artifact/data/compute proposal for later experiment approval. They may prioritise hosted-route contract/data-flow review or require one-photo-only feasibility. No experiment, service connection, paid resource, backend or permanent stack is authorised by this report.

## Adversarial findings and verification boundary

- AI challenged the assumption that a saree-labelled dataset proves undraped input; the cultural benchmark's worn-photo extraction does not. Licensing separately flagged source-image rights.
- Licensing challenged treating the core FASHN Apache grant as whole-pipeline clearance. AI and lead independently inspected the pinned parser construction/use and the inherited licence text; the shipped chain remains uncleared, without making a universal legal ruling on other configurations.
- Performance challenged inference-only, native-resolution and GPU-brand extrapolation. The faster two-stage paper remains a research hypothesis; no completed retail or percentile result follows.
- Lead challenged the Runpod cloud-tier label inferred from parsed radio controls. Performance reopened the FAQ, which explicitly confirms Secure Cloud and the rate/billing basis; this factual point is resolved.
- Published evidence, engineering estimates and unvalidated assumptions remain distinguishable. Sources blocked by 404, anti-bot or unresolved release access are identified in the specialist ledgers; no authentication bypass or speculative model execution was used.

Complete document/link/integrity and estimate checks passed; a fresh independent reviewer reopened material primary sources and returned READY FOR OWNER RESEARCH REVIEW after two minor stale-status corrections were rechecked. Review readiness is not commercial clearance or permission for dependent implementation. Actual check results, source-review scope and finding disposition are recorded in [PROGRESS](../docs/PROGRESS.md). Owner capture/evaluation/rights-route decisions remain open.
