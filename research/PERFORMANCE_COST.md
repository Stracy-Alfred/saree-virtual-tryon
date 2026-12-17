# Performance, resources and conditional cost estimates

Research date: 2026-12-06, Asia/Calcutta. Stage G2: public-source research and a proposed experiment gate. **No inference, model loading, download, installation, cloud job or application benchmark was performed.** All timing below is published by others; all cost arithmetic is conditional. No model, GPU, provider, region, budget or permanent stack is selected.

Sources governing this assessment: [PRD](../docs/PRD.md) §§6–10, 12–14, 19–24 and appendices; [requirements](../docs/REQUIREMENTS.md), especially PF-01–05 and AG-01–05; [research protocol](../docs/RESEARCH_PLAN.md); [dated hardware assessment](../docs/ASSESSMENT.md); [workflow](../docs/ENGINEERING_WORKFLOW.md) and [tool boundaries](../docs/TOOLS.md). The original PRD remains unchanged. Licence eligibility is a prerequisite independent of performance; see [licensing research](LICENSING_REVIEW.md) when integrated.

## Finding and evidence states

The inspected sources do **not establish simultaneous** on-the-spot undraped-saree capture, identity/body/textile/material fidelity and 5–7 seconds from submission to visible tablet image. Fast garment-transfer research makes bounded investigation reasonable; it does not validate this product. Missing saree evidence is not proof of impossibility. The next useful result is a falsifiable quality/capture experiment, followed by timing only for quality-qualified configurations.

- **Published:** source authors' reported conditions/results, not reproduced here.
- **Measured locally:** none for generation, memory, throughput, network or cost. Earlier hardware inventory is a dated observation only.
- **Engineering estimate:** explicit arithmetic/scenarios below, not measured or promised performance.
- **Unknown:** unsupported details, including percentile tails, full pipeline resources, licensing clearance and output acceptance rate.

## Published candidate conditions and their limits

Source pages were inspected on the research date. Mutable repository/model-card pages identify visible revisions where available; an approved experiment must pin full revisions, actual files and environment independently. Timing under one GPU/configuration must not be transferred to another GPU by price, VRAM or branding.

| Candidate / source | Published information | Limits for this PRD |
|---|---|---|
| FASHN VTON v1.5, official [model card](https://huggingface.co/fashn-ai/fashn-vton-1.5), visible model-repository revision `7720683` | Approximately 5 seconds on H100; approximately 8 GB inference VRAM; native output 576×864; automatic bf16 on Ampere+; default 30 sampling steps and one sample. | Card does not tie its timing to a complete benchmark configuration, H100 variant, batch, warm/cold state or percentile. Its own limitations include imperfect body-shape preservation. These claims do not establish actual saree draping or target-resolution fidelity. |
| CatVTON, official [model card](https://huggingface.co/zhengchong/CatVTON) | Approximately 8 GB at 1024×768 with bf16, also advertised as below 8 GB. | A documented configuration, not a universal minimum or this project's measured peak. Mask generation and all pipeline overhead still require measurement. |
| IDM-VTON, original [repository](https://github.com/yisol/IDM-VTON) and CatVTON authors' [paper v1, Table 2](https://arxiv.org/html/2407.15886v1) | The comparator paper reports IDM module-loading memory 26.04 G, OOTDiffusion 10.20 G and CatVTON 4.00 G. | These are another group's module-loading comparison, explicitly not demonstrated peak execution VRAM. They cannot certify that a given 24 GB or smaller device runs the complete selected pipeline. Original authors' full end-to-end timing was not established by this review. |
| OOTDiffusion, original [repository](https://github.com/levihsu/OOTDiffusion) | Releases garment-transfer checkpoints for half-body VITON-HD and full-body DressCode. | Formed garment coverage does not demonstrate undraped textile mapping. Full-pipeline latency and peak VRAM remain unverified here. |
| Leffa, official [README](https://raw.githubusercontent.com/franciszzj/Leffa/main/README.md), announcement 2025-01-09 | Reports float16 inference at 6 seconds/image on A100 after an earlier acceleration update. | Resolution/settings used for that timing, A100 variant, batch, preprocessing inclusion, warm/cold state and percentiles are unspecified in the announcement. Not a six-second tablet experience or saree proof. |

The CatVTON memory figures describe different scopes: module-loading memory in the paper versus a higher-resolution inference configuration in the card. Treating 4 G as a verified full-pipeline minimum would erase that distinction. None of these claims measures this laptop.

The later [CatVTON paper v2](https://arxiv.org/html/2407.15886v2), Table 2, adds the original authors' inference comparison on one A100, batch one, averaged over ten runs of the **same input**:

| Method in CatVTON authors' comparison | Seconds at 512×384 | Seconds at 1024×768 | Reported memory usage at 1024×768, source units |
|---|---:|---:|---:|
| CatVTON | 2.58 | 9.25 | 5940 M |
| IDM-VTON | 12.96 | 17.32 | 18916 M |
| OOTDiffusion | 4.76 | 36.23 | 8892 M |

Those memory-usage values are separate from module-loading Table 3; no assertion that they cover complete tablet-service peak VRAM is justified. Repeated same-input means do not establish tails, cold loads, diverse sarees or full end-to-end performance. These figures and the next comparison use different hardware/protocols and must not be combined into a single ranked speed benchmark.

The recent primary [STAR-VTON/VAR-VTON preprint v3](https://arxiv.org/html/2607.11233v3), §5.1/Table 1 and Appendix A, supplies a better-specified **comparative inference** experiment: RTX 3090, bf16, average over ten images, 1024×768 main benchmark; fixed text conditions pre-encoded and excluded. It reports:

| Method in that authors' comparison | Steps | Seconds/image |
|---|---:|---:|
| IDM-VTON | 30 | 10.54 |
| OOTDiffusion | 20 | 8.66 |
| CatVTON | 50 | 13.78 |
| VAR-VTON, structural stage | 13 | 1.74 |
| STAR-VTON, with refinement | 14 | 3.54 |

These are the STAR authors' reruns, not original developers' claims or our measurements. Their framework separates structure synthesis and pixel refinement. Batch size, cold/warm behaviour, peak VRAM and retail network time are not established. Ten-image mean timing provides no reliable P95/P99 assurance. Release/licence reproducibility is still a gate; garment benchmarks do not verify undraped sarees. The faster structural stage must not be ranked as fidelity-equivalent to its refined output.

The [Ai-Phygifyt FASHN fork](https://github.com/Ai-Phygifyt/fashn-vton-1.5) is a separate author-reported saree experiment, not official FASHN validation. Its claimed small-GPU operation does not validate minimum VRAM, retail timing or full-resolution textile fidelity. Its README acknowledges simplified draping and missing distinct waist pleats; inspect these failure cases before any performance comparison. No fork was executed here.

**Resolution arithmetic, not a scaling model:** 576×864 is 497,664 pixels versus proposed 1024×1536 = 1,572,864: 31.640625% of the target area. A 768×1024 image has half the target pixels. No linear relationship between pixel count and inference time/VRAM is assumed. Resizing/upscaling changes displayed dimensions; it does not verify recovery of an actual border, motif, pallu or embroidery detail absent from model output. Native low-resolution diagnostics may inform research but cannot silently replace the PRD's proposed output or mandatory textile fidelity.

## The actual 5–7 second question

Use the PRD clock: valid-input submission on the tablet to decoded image visibly rendered there. Instrument at least:

`T_total = upload + validation + queue/admission + customer preprocessing + saree preprocessing + inference + postprocess/quality checks + result transfer + tablet decode/render`

Include worker/model cold loading in the request that causes it, or explicitly measure and provision a justified warm-worker policy. If stages overlap, record their critical path; do not double-count overlapping intervals or infer end-to-end percentiles by adding stage percentiles. The PRD's 6.7-second illustration contains 2.9 seconds outside its 3.8-second inference allocation. Substituting the published approximate five-second FASHN number gives 7.9 seconds **only as arithmetic using incompatible, unmeasured assumptions**, not a prediction. It demonstrates why inference alone cannot establish the target. A 3.54-second research timing similarly cannot certify 7 seconds after capture/processing/network adaptations.

Minimum transfer serialization, using decimal MB and Mbps, is `8 × bytes / (Mbps × 1,000,000)` seconds. Hypothetically, two 2 MB inputs total 4 MB: 1.6 seconds at effective 20 Mbps upstream, or 0.32 seconds at 100 Mbps. A 2 MB result takes 0.16 seconds at effective 100 Mbps downstream. This excludes RTT, TLS/HTTP overhead, retransmission, other users, server processing and tablet rendering. Thus 4 MB inside an illustrative 0.5-second upload allocation alone requires at least 64 Mbps effective upstream before overhead. Extra fabric-region views improve evidence coverage but consume bytes and capture time; the capture protocol and speed claim must be evaluated together. Capture before valid submission is outside PF-01's clock but must also be reported as customer/store workflow burden.

First trial and repeated same-session trials are different cohorts. Reuse only permitted customer preprocessing with explicit invalidation/deletion and quality-equivalence checks; a cache hit cannot conceal first-trial latency or persist beyond consent/session policy. Preserve material conditioning, protected face/background processing and output rejection checks in every timing configuration where required for quality.

For a proposed single-inference-slot worker with measured service time `s`, ideal saturation capacity is at most `3600/s` attempts/hour, before other overhead. This is a mathematical upper bound, not a supported workload. Example only: `s=5 seconds` implies at most 720 attempts/hour; a simultaneous second request can wait approximately one service interval if queued. More requests increase waits. A batch may improve throughput while delaying individual requests; neither batching nor additional concurrent GPU jobs is approved or assumed to preserve latency/VRAM/quality.

Before claiming P95, specify GPU count/variant, loaded processes, batch, arrival process/bursts, tablets/stores, first/repeated trial mix, worker warm/cold fractions, network/device conditions and admission rules. Bound queue length, age and per-store demand; report overload rejection/timeout/cancellation counts and time to a clear error. Capacity and a utilisation target need actual load testing; `arrival rate < service rate` is necessary for a stable simple queue but does not guarantee a short tail. Removing slow, rejected or failed trials from the denominator must not manufacture a fast successful system.

The PRD percentile/success numbers are proposed acceptance criteria, with owner definitions still open. Report eligible-input completion and quality-approved-output rates separately; include all submissions, unsupported/recaptured cases, quality failures, infrastructure failures and bounded retries. A quality-approved latency distribution needs explicit conditional denominator **plus** failure rates and timeout treatment. Do not promise P99 from a small demo set or treat missing timing as zero.

## Local machine and storage preflight

The [2026-12-06 assessment](../docs/ASSESSMENT.md#hardware-and-storage) observed Intel Core 5 120U, approximately 16 GiB installed RAM, integrated Intel graphics, no verified dedicated inference VRAM/CUDA GPU, and 36.71 GiB free disk. These are transient inventory observations. No local generation/runtime guarantee follows; a CUDA-oriented published GPU result is not a laptop benchmark. Documentation/control work can continue; local GPU generation suitability is unknown and should not be the default experiment assumption.

Only public **file listings and metadata** were read, not weight payloads. Decimal GB shown by model hosts is not GiB; repository totals include alternatives and are not the exact needed subset.

| Official model listing, visible short revision | Observed displayed size | What is missing before any download |
|---|---:|---|
| [FASHN v1.5 weights](https://huggingface.co/fashn-ai/fashn-vton-1.5/blob/main/model.safetensors), file revision `0a14430`; repo `7720683` | `model.safetensors` 1.94 GB; published SHA256 `d6cd38286885bc29fa487ea9383f80ffeb95862e7747c630d42c5d3c05bdd35a` | Pose/parser artifacts, runtime/dependencies, caches and scratch; main weight size is not the entire environment. Hash is metadata, not locally verified content. |
| [CatVTON listing](https://huggingface.co/zhengchong/CatVTON/tree/main), `2969fcf`; [mix attention subtree](https://huggingface.co/zhengchong/CatVTON/tree/main/mix-48k-1024), `bcb9b0f` | Whole repo 1.42 GB; selected mix subtree 198 MB | Required base model and selected preprocessing dependencies are additional; the 198 MB adapter is not a standalone engine. |
| [IDM-VTON listing](https://huggingface.co/yisol/IDM-VTON/tree/main), `585a32e` | Whole repo 29.4 GB | Needed variants, prerequisites, duplicate/cache behaviour and environment footprint unverified. |
| [OOTDiffusion listing](https://huggingface.co/levihsu/OOTDiffusion/tree/main), `c79f9dd` | Whole repo 15.9 GB | Selected checkpoint and prerequisite subset, environment and runtime scratch unverified. |
| [Leffa listing](https://huggingface.co/franciszzj/Leffa/tree/main), `61d3390` | Whole repo 36.8 GB; each try-on checkpoint 7.21 GB; pose-transfer checkpoint 20.9 GB | A full snapshot includes unnecessary alternatives for a one-model diagnostic; required subset and dependency/base/preprocessing closure need review. |

Apply the [research-plan peak-disk formula](../docs/RESEARCH_PLAN.md#resource-and-cost-estimates-formulas-not-benchmarks): download/transient chunks + extracted/working weights + retained caches + environment/tools + duplicate/checkpoint copies + approved inputs/derivatives + logs/build/scratch + owner-approved safety reserve, subtracting only verified shared/nonoverlapping bytes. Include extraction and cache coexistence. No complete environment footprint has been verified; therefore none of the listed candidates has a verified laptop storage-fit result. Leffa's 36.8 decimal GB is about 34.27 GiB before environment, safety reserve and derivatives; comparing it with 36.71 GiB alone is unsafe.

Record both host RAM and GPU peak allocated/reserved memory, device process total, batch/concurrency and load-time transients. Weight-file bytes are not peak VRAM. Decode memory grows with `width × height × channels × bytes/channel × simultaneous buffers × concurrent jobs` plus weights/activations/runtime overhead; compressed file bytes do not bound decoded memory. Pin versions, estimate all components, remeasure free disk/RAM, establish cleanup/recovery and obtain scoped approval before any installation/download/run. RAM, disk and paid GPU storage ceilings belong in that proposal.

## Official price snapshot and billing boundaries

USD public list-price snapshot inspected 2026-12-06; taxes, exchange rates, credits, discounts and negotiated terms excluded. Prices change and must be requoted before approval. These are rental resource rates, not a saree-generation API price or commercial recommendation. No India/other region, quota or capacity availability has been checked, and no account was created/connected.

| Provider / resource | Public unit rate | Billing/selection limits |
|---|---:|---|
| Modal Functions H100 SXM5 | $0.001192/GPU-second = $4.2912/GPU-hour | Serverless GPU rate only; VRAM size is not stated in this price row and was not independently confirmed for an allocated instance. |
| Modal Functions L4 | $0.000206/GPU-second = $0.7416/GPU-hour | Different GPU, no model timing inferred. CPU $0.0000131/physical-core-second and RAM $0.00000222/GiB-second are additional. |
| Runpod Secure Cloud Pod H100 SXM, 80 GB | $4.39/GPU-hour | Dedicated instance, billed per second; running idle time counts. |
| Runpod Serverless H100, 80 GB | $5.89/GPU-hour equivalent = $0.001636111…/GPU-second | Public serverless worker rate; H100 subtype not fixed by this row. Active-worker discount requires sales inquiry; do not apply older assumed discounts. |

Sources: [Modal pricing](https://modal.com/pricing); [Runpod pricing](https://www.runpod.io/pricing), page updated 2026-12-03. The Runpod FAQ explicitly identifies the $4.39/hour H100 SXM rate as Secure Cloud with per-second billing and no commitment; this label is not inferred from the unselected radio inputs in the parsed table. Neither table establishes a local-near-store processing region. Modal's pricing lists region-selection multipliers of 1.15–1.75×; region/data-policy choice remains unapproved.

Modal states there is no minimum usage-time increment; its pricing FAQ includes billed application loading. The [current cold-start guide](https://modal.com/docs/guide/cold-start) describes a default 60-second scale-down demand window, billing for allocated idle resources and possible earlier scale-down; actual container lifetime is not a guaranteed fixed tail. Warm capacity has a real cost. [Billing documentation](https://modal.com/docs/guide/billing), [pricing FAQ](https://modal.com/pricing). The lead resolved `/websites/modal` and fetched the focused concept with standalone Context7, then reopened official pages. Retrieved and live wording differed on window semantics/configuration range; no range or SDK setting is recommended here, and the cost scenario remains explicitly conditional. No sign-in, connection or permission change occurred.

Runpod [serverless billing source](https://raw.githubusercontent.com/runpod/docs/main/serverless/pricing.mdx) bills worker start to full stop, rounded up to a second, including model initialisation, execution and waiting (default five-second idle timeout); stopped scaled-down workers are unbilled. Active workers stay running. Container storage is billed in five-minute intervals at approximately $0.10/GB-month; standard network volumes are $0.07/GB-month below 1 TB, $0.05 above. Its [main pricing page](https://www.runpod.io/pricing) also lists running volume $0.10/GB-month and idle volume $0.20/GB-month. Region-specific volume availability and egress terms were not verified; do not treat unverified network charges as zero.

Modal [egress documentation](https://modal.com/docs/guide/network-egress-billing) lists $0.04/GiB after plan allowance (Starter 1 TiB/cycle), effective 2026-10-01. Its [pricing page](https://modal.com/pricing) lists volumes $0.09/GiB-month with 1 TiB/month included. Allowance eligibility is not a project entitlement or spending approval; gross scenarios below deduct no promotional credits. Backend, storage/transfer outside these services, observability, licence fees, engineering and support are additional unknowns.

## Representative hosted FASHN snapshot

Public sources inspected 2026-12-06 without authentication or API calls: [FASHN API pricing](https://fashn.ai/pricing), specifically its API section, and the [Virtual Try-On v1.6 reference](https://docs.fashn.ai/api-reference/tryon-v1-6). This is a separately operated hosted model, identified as `tryon-v1.6`, marked stable and released 2025-06-25. It must not be treated as the open v1.5 weights or their benchmark/licence terms.

| Published API fact | Snapshot and evidence limit |
|---|---|
| Purchase/unit price | $0.075 per API credit; minimum purchase $7.50 for 100 credits. No API free credits; purchased credits expire after 12 months and are nonrefundable. App subscriptions and app trial credits are separate. |
| Output charge | v1.6 uses one credit per output image: $0.075 per billed output at this on-demand rate. Multiple outputs consume multiple credits. Pricing says failed requests are not charged; no assumption of refunds for technically successful but visually rejected outputs is justified. |
| Processing scope | Documentation says inputs are processed at 864×1296 pixels. This does not establish native output at the PRD's proposed resolution or actual saree-detail fidelity. |
| Vendor typical processing time | Performance mode about 5 seconds; balanced about 8 seconds; quality about 12–17 seconds depending on input resolution. The same documentation warns performance mode can compromise quality. These are vendor claims with no published percentile, retail workload, GPU or region conditions established here. |

The published processing times omit a demonstrated submission-to-visible-tablet measurement and cannot establish P95≤7 seconds. Fast mode cannot pass by lowering mandatory identity/textile quality. Hosted processing, private transfer/retention, eligibility and commercial terms need their own [licensing/privacy review](LICENSING_REVIEW.md); self-hosted parser findings cannot automatically be transferred to this hosted service. No hosted service, image transfer or spending is approved.

Conditional economics: if `q_b` is accepted previews divided by **billed output images**, image charges alone are `$0.075 / q_b` per accepted preview: $0.09375 at assumed `q_b=0.8`, or $0.15 at `q_b=0.5`. Neither acceptance rate is measured. Include paid retries/multiple candidates in the billed denominator; separately report free failed requests, their latency and all submissions. Minimum prepaid spend, unused/expired credits, backend/network/storage/support and owner-approved quality rules affect actual cost. These hosted image charges and the GPU-only rental examples below cover different cost boundaries and do not establish a cheapest viable route.

## Cost arithmetic: scenarios, not benchmark-derived budgets

Let `r` be GPU dollars/second; `g` total GPU execution seconds per attempt; `b` billed cold-load plus idle-tail seconds allocated per attempt; `q` quality-approved outputs / attempts. For this simplified equal-duration scenario:

`GPU cost/attempt = r × (g+b)`

`GPU cost/accepted preview = r × (g+b) / q`

Use measured sums for real workloads because failed attempts, retries and cold workers need not have equal duration. The complete metric is `(all billed compute, including idle/cold/retry + storage + egress + other service/operations costs) / quality-approved previews`. Keep per-submission retry/recapture counts; unlimited retries can hide both cost and delay. If `q=0`, no finite accepted-preview cost exists.

The following GPU-only examples assume one worker, no batching, **hypothetical** 5/10/30 total execution seconds per attempt, `b=0`, no billing rounding and no region surcharge. These durations are not attributed to any candidate or forecast. The zero-overhead assumption intentionally understates a deployed service.

| GPU rate basis | 5 s/attempt | 10 s/attempt | 30 s/attempt |
|---|---:|---:|---:|
| Modal L4 | $0.001030 | $0.002060 | $0.006180 |
| Modal H100 SXM5 | $0.005960 | $0.011920 | $0.035760 |
| Runpod Serverless H100 | $0.008181 | $0.016361 | $0.049083 |

For 100 hypothetical ten-second Modal H100 attempts, GPU execution costs `100 × 10 × 0.001192 = $1.192`. At assumed `q=0.8`, 80 accepted outputs yield $0.0149 GPU-only per accepted preview. At `q=0.5`, it is $0.02384. This is a sensitivity illustration; neither acceptance rate is measured. CPU/RAM example: ten seconds at **assumed** two physical cores and 16 GiB adds `10 × (2×0.0000131 + 16×0.00000222) = $0.0006172` per attempt, before billed loading/warm time.

An isolated hypothetical Modal H100 request with ten execution seconds, **if** resources remain allocated for another 60 idle seconds, costs `(10+60)×0.001192 = $0.08344` in GPU time before cold loading. This is a retained-window scenario, not a guarantee that every request bills that tail. Shared tails must be allocated across requests that use them. Under Runpod's stated default five-second tail, a hypothetical ten-second request with no cold time is `ceil(10+5)×5.89/3600 = $0.0245417` GPU-only. Neither provider's loading time is assumed zero in the real cost model.

For a dedicated H100 Pod retained for **assumed** eight hours, `8 × $4.39 = $35.12` GPU cost. If that day produces 100 quality-approved previews, allocation is $0.3512/preview; with 1,000, $0.03512. These are demand scenarios, not throughput promises. General single-slot formula with execution utilisation `u` and equal measured service time `s` is `rate_per_hour × s / (3600 × u × q)` GPU dollars/accepted preview, excluding startup and ancillary costs. Low utilisation and quality failures multiply unit cost. Provisioned hours, rather than inference seconds alone, pay for warm low-tail service.

Illustrative ancillary arithmetic: 20 GB of Runpod standard network storage retained a full month below 1 TB is `20×$0.07 = $1.40` before billing-policy/proration checks. One GiB of Modal egress beyond allowances is $0.04; 1,000 decimal 2 MB results total approximately 1.86265 GiB and would cost about $0.07451 **if every byte were above the allowance**. Derivatives and internal transfers can add bytes. These are not project storage or egress requirements.

No local hardware procurement/amortisation estimate is supplied: suitable hardware, local electricity/cooling/support costs and measured service life/load are unknown. Cloud list rates alone cannot establish lowest total cost or business viability. Owner budget, acceptable utilisation, accepted-preview cost target and experiment cap remain open.

## Proposed sequential experiment gate

1. **Rights and capture first:** resolve exact component/model/data rights and approve supported capture/style/material envelope, provenance, quality rubric, consent/deletion and rejection rules. A generic flat-lay garment example is not sufficient. The licensing specialist has flagged FASHN's parser lineage; defer to the exact linked rights ledger rather than infer full-pipeline clearance from Apache labels.
2. **Resource preflight, before downloads:** identify exact model/dependency manifests and revisions; bound network bytes, peak disk including caches/environment/scratch, CPU/RAM/VRAM, run count and storage expiry. Proposed compute should initially allow one inference at a time; the owner chooses GPU/provider/region, external-data permission and dollar/time caps. No current approval covers those actions.
3. **Small fidelity diagnostic:** after scoped approval, use the smallest properly licensed, consented or synthetic/authorised set that tests full fabric, border, pallu, fine motifs, identity/body and at least contrasting material behaviour. Record failed/unsupported outputs and capture burden. Stop on critical identity/textile/privacy/licence errors, repeated OOM or resource-cap breach; investigate before expansion.
4. **Baseline measurement:** only for quality-qualified configurations, retain seed/configuration and measure first/repeated trial, cold/warm process, peak and repeated-run memory/disk, each pipeline stage and client visible-image timing. Declare tablet/network and workload. Use a locked holdout and sample plan large enough for the intended percentile inference; current small-paper averages are insufficient.
5. **Quality-preserving optimisation and load:** one change at a time, with matched quality review and rejection denominators. Recheck output at approved resolution; test queue/admission, burst/concurrency, timeout/cancel/OOM/recovery and deletion. Compare accepted-preview cost with billed time/charges. A lower step count or omitted refinement cannot pass by speed alone.
6. **Independent review and owner decision:** evidence may show quality infeasibility, capture mismatch, excessive latency/cost, rights gaps or support for a next bounded experiment. None automatically approves permanent architecture, application implementation or commercial claims.

## Verification and remaining review

This specialist read the governing documents and used public official repositories, papers, model listings and provider pages. Public source failures occurred for CatVTON GitHub/raw README, a Leffa inference-file URL and a guessed FASHN pose directory; no code/weights were fetched or commands executed from them. CatVTON's official author model card/paper supplied the cited claims; unknown directory/default details remain unknown. Source access failure is not a passing runtime check.

Executed local standard-library inspections on 2026-12-06 returned exit 0: readback; local file/heading destinations resolved; no trailing whitespace/conflict markers; recalculated pixel ratio, GB/GiB conversion, GPU rates, CPU/RAM, billed-tail, hosted acceptance-cost and transfer arithmetic. PRD SHA256 remained `9BEE62E18FED0A8682CE00E445A8274B23DE80B06A82D3AFB6DFA928877DF6EF`. Reopened the original CatVTON v2 and STAR v3 benchmark tables and both GPU-provider price pages; the Runpod FAQ independently confirmed the Pod tier/billing label. Hosted follow-up used exactly two official public pages, with no authenticated request, inference call or customer upload. Only this owned performance document was edited by this specialist. These are documentation checks, not product tests.

Hosted-follow-up check failure/recovery: the first command completed its assertions but failed when printing the Unicode readback through Windows cp1252 (`UnicodeEncodeError`, exit 1). Closure stopped; setting stdout to UTF-8 and rerunning the full assertions/readback succeeded, exit 0: 10 local links resolved, hosted arithmetic checked, 35 total links and unchanged PRD hash. No product requirement or check was weakened.

Cross-specialist challenge: AI reviewer was warned about native-resolution mismatch and inference-only claims; licensing reviewer challenged treating FASHN's core licence as whole-pipeline clearance. This report preserves both dependencies. Fresh independent integrated review, semantic source/claim inspection and final lead progress/integrity checks remain required before the research checkpoint closes. No application, GPU or production test has passed through this documentation work.
