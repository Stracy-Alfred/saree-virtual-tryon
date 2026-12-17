# Runtime footprint and latency

Status on 2026-12-07 (Asia/Calcutta): planning assessment. Each figure below is labelled by source. Worker availability, exact dependency closure and model working sets remain open.

## Hardware and compatibility

- **Observed locally:** Python 3.13.5, C: free 33,604,993,024 bytes (31.30 GiB) on the lead check, fluctuating; current CIM access denied in sandbox; no `nvidia-smi` on PATH. The prior approved [hardware inventory](../docs/ASSESSMENT.md#hardware-and-storage) found Intel Core 5 120U, 16 GiB installed and Intel integrated graphics, with no verified NVIDIA device. Use as a control/documentation machine. A CPU-only model run, Intel acceleration or shared GPU memory has no approved path or measured fit.
- **Proposed worker:** Linux x86-64, CUDA-compatible L4-class device (24 GB nominal per [NVIDIA](https://www.nvidia.com/en-us/data-center/l4/)), four physical cores, 32 GiB RAM, 80 GiB private storage. One resident engine, one generation at a time, bf16 after device/kernel checks. Projected peak >22 GB device memory or >28 GiB host RSS blocks admission. Record backend units and actual usable memory; retain the frozen headroom thresholds. Shared/runtime services also consume host RAM, so check total worker/cgroup memory alongside process-tree RSS and stop if available physical headroom is inadequate.
- **Published:** FASHN reports ~8 GB VRAM and ~5 s on H100 for its 576×864 release, with timing conditions incomplete. BFL reports roughly 13 GB VRAM for klein 4B with unspecified matching reference conditions. Claims describe author configurations. There is no measured worker load, volume throughput, GPU placement, decode overhead, output time or memory for EXP-0.1. [FASHN research](https://fashn.ai/research/vton-1-5), [pinned BFL model card](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B/blob/e7b7dc27f91deacad38e78976d1f2b499d76a294/README.md)
- **Evaluation scope:** P1 bf16 sampler plus pose inference, no restricted parser. P2 bf16 with model CPU offload; measure host copies, loading conversion, VAE passes (two versus four references), PCIe copies and transient activations. Estimate for four full-size RGB buffers per reference across four 12 MP references is 576,000,000 bytes before decode workspace, tensor duplication or model memory. No quantisation, automatic CPU model fallback, GPU upsizing or hidden pose execution-provider fallback. An approved separate compatibility or configuration change needs calibration revalidation and appropriate scope approval.

## Reproducible dependency and measurement record

CPU fallback would require a separate software/backend, memory and timing proposal. A CPU-only result would address a different configuration and cannot substitute for the frozen CUDA study's memory or timings.

| Chain | Enumerated dependencies and unresolved choices |
|---|---|
| Shared process and native stack | CPython patch build, base OCI image manifest/platform/layer digests, OS packages/glibc, kernel/driver/GPU UUID and capabilities, CUDA runtime and redistributables, cuDNN and other native dependencies actually selected, torch CUDA wheel and backend kernels, safetensors, NumPy, Pillow plus actual JPEG/PNG/etc. libraries, hub/cache tooling if present, SSL/CA and complete dependencies. Select exact distributions only from compatible metadata. |
| P1 | Reviewed Apache source + new parser-free patch/build; matched torch/torchvision wheels, ONNX Runtime GPU and its CUDA/cuDNN ABI, OpenCV, tqdm, einops, matplotlib and transitive components if retained by reviewed source, plus build tools such as setuptools/wheel if used. Stock lower-bound declaration (Python ≥3.10, classifiers 3.10–3.12) includes prohibited parser. Prevent both package resolution and transitive import/download. |
| P2 | Diffusers exact source commit and reviewed deterministic build; Transformers (pinned model metadata records 4.56.1 and model index records Diffusers 0.37.0.dev0), Accelerate, Tokenizers, Hub/optional transfer library if resolved, and complete dependency closure. The metadata versions are clues. Verify imported classes, native list path, CUDA bf16 and actual two/four-reference offload path with the resolved stack. |
| Build and execution proof | Candidate-specific lock/SBOM record per artifact `role, package, version/revision, source URL, target tag/platform/ABI, bytes, SHA256, licence/notices, advisory disposition, dependency parents`. Include build-only and container-provided dependencies. Compare closed graph, platform tags and driver/library compatibility on paper before requesting acquisition. Require reviewed immutable payloads and an observed import/load probe under the separately authorised runtime stage. |

Neither resolver output nor a complete wheel/OCI hash list has been established. Select the exact CPython patch from the intersection of supported candidate package/wheel tags, then match torch and torchvision with actual release pairs and the runtime/driver compatibility. Context7 resolved PyTorch and returned a distinction between CUDA binary support and device availability, but did not establish a compatible release set. Compatibility and licence checks remain hard blockers. [PyTorch release matrix](https://pytorch.org/get-started/previous-versions/), [ONNX Runtime CUDA compatibility](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html), [artifact manifest](ARTIFACT_MANIFEST.md)

A concrete P2 mismatch blocks copying the serialized Transformers version into the lock: pinned Diffusers declares Hub `>=1.32.0,<3.0` and Transformers v4.56.1 declares `>=0.34.0,<1.0`. Their ranges have no intersection. Pinned Diffusers also declares a Python ≥3.11 dependency entry; verify the built package metadata on the selected platform. Find a compatible Transformers/Hub release pair with public metadata, retain the Diffusers commit, and later verify the Qwen classes, exact tokenizer outputs, manifest import and numerical behavior in authorised calibration. Context7 did not supply this exact dependency join; the specialist read the immutable source tables. [Diffusers table at pin](https://raw.githubusercontent.com/huggingface/diffusers/f982295e2833b737f19b48de06cf1311aafb7462/src/diffusers/dependency_versions_table.py), [Transformers v4.56.1 table](https://raw.githubusercontent.com/huggingface/transformers/v4.56.1/src/transformers/dependency_versions_table.py)

Later, measure before imports, during mapped/loading/conversion and warm-up, at first and repeated S1 and G3 calls, after cancellation and after cleanup. Log monotonic wall times plus synchronised accelerator stage times with instrumentation overhead, runtime allocated/reserved and device-level peak memory, process tree RSS/worker memory, disk/cache peaks and actual bytes transferred. Include sampling interval, missed spikes and missing counters. Reconcile wall clock across overlapping stages and record dimensions, backend, clocks, build/driver, cold/warm and first/reused inputs separately. A permitted readiness probe uses approved nonpersonal fixtures and creates no extra scientific generation slots. No unregistered warm-up generation, replacement seeds, silent fallback or bypass of smoke checks.

## Capacity and acquisition

| Peak allocation | GiB | Basis |
|---|---:|---|
| Unique allowlisted packs | 18 | P1 weights 2,294,813,897 bytes; P2 weights 15,964,212,614 bytes; combined weights 18,259,026,511 bytes (17.005 GiB), plus 15,938,706 bytes of enumerated P2 small files. |
| Acquisition/cache coexistence | 18 | Allow partial blobs or one additional copy until actual cache/layer behavior is proved. |
| Runtime/build | 16 | Estimate for source, native wheels, layers, cache and build/extraction, pending exact resolution. |
| Private data | 6 | 152 retained capture attempts + 12 negatives at 10 MiB each = 1,640 MiB. 256 outputs at 10 MiB = 2,560 MiB. At most 1,944 MiB remains for controls, annotations, other copies, staging and private manifests. Count any private scratch within this cap, including approved remote transit copies. |
| Other scratch/log | 6 | Bounded non-private working/execution needs; no photo payload in logs. |
| Free reserve | 16 | Stop admission at 64 GiB used or <16 GiB free. Observe allocated file and container/cache usage, not just directory apparent size. |
| Total | 80 | Projected envelope requiring separate worker and approved capture storage. |

36 GiB maximum network acquisition including layers, wheels, failed transfer bytes and retries. Known files leave about 18.98 GiB in that cap; the remainder is a ceiling and carries no verified runtime size. If dependency/build extraction, space, bandwidth or residency cannot fit, stop before any acquisition request for that configuration. Recompute peak coexistence across every approved disk and never use the safety reserve as work space.

## Submission-to-visible-result budget

The [PRD](../docs/PRD.md) gives this indicative 6.7 s journey. Treat these as design allocations for a future integrated system on a declared tablet, network and concurrency. Capture and recapture effort are measured separately.

| Stage | Budget seconds | Future measurement |
|---|---:|---|
| Upload | 0.5 | Client submit to receipt; bytes, transport overhead and mobile/store throughput |
| Validation | 0.2 | Manifest, consent/admission, decode/orientation checks |
| Person preprocessing | 0.5 | Candidate's actual input work, including detection or reference processing as applicable |
| Saree preprocessing | 0.4 | Input resize/tensors/encodes; identify shared stage costs and avoid double counting |
| Scheduling | 0.3 | Dispatch/queue delay, including cold/allocated wait in separate traces |
| Inference | 3.8 | Denoise/sampler and generation operations mapped to measured critical path |
| Postprocessing | 0.5 | Decode where attributable, validation, output encoding/write |
| Delivery/display | 0.5 | Result transfer, client decode/render, visible frame |
| Total | 6.7 | Monotonic client-submit to visible-result clock |

Conditional arithmetic: 4 decimal MB at effective 20 Mbps takes 1.6 s before overhead; 0.5 s requires 64 Mbps effective. A 5 s stage plus the other 2.9 s budgets equals 7.9 s if those stages do not overlap. The FASHN vendor's timing boundary is unclear, so this is a sensitivity example, not a measured prediction. No comparable pinned P2 saree/multi-reference/L4 timing evidence was established. The frozen 120 s per-slot watchdog is separate. Qualify timing by actual resolution, arms, successes and rejected/failure/timeout counts. Diagnostic runs report engine/harness time and descriptive P50/P95, with timeouts as censored failures. The current stage executed no model workload. Future commercial verification still needs real client timing across conditions and quality/success denominators for PRD proposed P50≤5 s, P95≤7 s, P99≤10 s and ≥95% success. Do not sum separately measured percentiles to infer an end-to-end percentile. [Evaluation timing rules](EVALUATION_SPEC.md)
