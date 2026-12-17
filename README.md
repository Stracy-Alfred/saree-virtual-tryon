# Saree virtual try-on

Commercial AI-assisted saree visualisation for physical retail stores. Actual customer and on-the-spot undraped saree photographs are core inputs. Identity, body proportions, garment fidelity, privacy and photographic realism are essential; the target is 5–7 seconds end to end.

**Current phase** — the local web MVP supports image uploads, Nivi selection, consent for external processing, previews, download and reset. Demo is the default. Genlook accepts the two uploaded images through its server-side adapter. Both Genlook and Vertex require separate approval for a live request. Commercial fidelity, latency and the production stack remain open.

To run the bundled demo using the existing Python environment with Pillow, set `MVP_PROVIDER=demo` and run `python -B -m mvp.server`. Open **http://127.0.0.1:8000** and select **Use demo images**. See the [MVP setup and provider guide](docs/MVP.md) for PowerShell commands and the live approval requirements.

Start with [AGENTS.md](AGENTS.md) for mandatory engineering rules.

| Document | Purpose |
|---|---|
| [Original PRD](docs/PRD.md) | Unmodified product requirements and proposed planning assumptions |
| [Requirements](docs/REQUIREMENTS.md) | Requirement classification, acceptance methods, dependencies and owner questions |
| [Engineering workflow](docs/ENGINEERING_WORKFLOW.md) | Sequential steps, stage gates, reviews and verification |
| [Traceability](docs/TRACEABILITY.md) | Instruction coverage and links to architecture, implementation and tests |
| [Assessment](docs/ASSESSMENT.md) | Dated repository, environment and resource observations |
| [Research plan](docs/RESEARCH_PLAN.md) | AI feasibility, data, licensing, quality and performance experiments |
| [Foundation proposal](docs/FOUNDATION_PROPOSAL.md) | Proposed structural layers, backend contract areas, risks and security strategy |
| [Tools](docs/TOOLS.md) | Assessed tools, narrow approved purposes, permissions and reusable-skill opportunities |
| [Progress](docs/PROGRESS.md) | Evidence checklist, failures, dependencies and approval queue |
| [Joint feasibility review](research/FEASIBILITY_REVIEW.md) | Consolidated evidence, alternatives, plain-language owner decisions and next gate |
| [AI candidates](research/AI_CANDIDATES.md) | Published candidate capabilities, input mismatches and falsifiable experiments |
| [Licensing review](research/LICENSING_REVIEW.md) | Code/weight/component/data/service terms and unresolved commercial rights |
| [Performance and cost](research/PERFORMANCE_COST.md) | Benchmark conditions, hardware/storage evidence and conditional cost scenarios |
| [Synthetic harness source](experiments/harness/) | Model-independent contracts, frozen matrix, simulated ledger and synthetic lifecycle |
| [Synthetic harness tests](tests/experiment_contract/) | Executed behavior, boundary, failure and cleanup checks using fabricated records |
| [Detailed experiment plan](experiments/EXPERIMENT_PLAN.md) | Integrated study, primary single-photo comparison, resources, sequential gates and next approval packet |
| [Capture and dataset specification](experiments/CAPTURE_DATASET_SPEC.md) | Photograph specifications, consent proposal, dataset splits and private provenance |
| [Evaluation specification](experiments/EVALUATION_SPEC.md) | Quality rubric, controls, exact run order, thresholds, failures and reporting |
| [Pipeline and resource specification](experiments/PIPELINE_RESOURCE_SPEC.md) | Candidate artifact pins, eligibility blockers, configuration, hardware and cost caps |

The `research/` directory contains public-source evidence reports; the approved synthetic contract harness and its tests are under `experiments/harness/` and `tests/experiment_contract/`. AI experiment execution and tooling still depend on separate approved work packages. Do not add customer data, credentials, model weights or private datasets to this repository.

The local MVP uses trusted fabricated fixtures for verification. Review and approve the provider, codec dependency and data handling before any live inference or untrusted photo intake.
