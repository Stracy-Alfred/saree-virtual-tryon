# Project engineering rules

## Authority and scope

- The later user brief explicitly approved the isolated local web MVP in `mvp/`, its offline demo and mocked Google adapters using installed tools. This overrides the earlier blanket application/backend hold only for that slice. Live provider access, spending, external transfer, tool/dependency changes, participant/customer collection, public deployment and Git writes still need separate approval. Keep the PRD and frozen EXP-0.1 unchanged. See [MVP guide](docs/MVP.md) and [progress](docs/PROGRESS.md).

- Additional scoped approval covers the H01–H12 disposable local synthetic contract harness in [EXPERIMENT_PLAN](experiments/EXPERIMENT_PLAN.md): model-independent metadata contracts, frozen study-matrix checks, simulated accounting/limits, a fixed local test-child lifecycle and task-owned fabricated files using existing Python standard library. It performs no AI inference and does not select a permanent stack. Model/image experiments, participant collection, installs/downloads, paid resources, backend/product implementation, cloud transfer and production remain gated.

- This file applies to every project task, session and subagent. Read it before acting; use the required reading below for the active stage.
- The product owner is the developer and final decision-maker for significant product and architectural decisions. Explain reasoning, alternatives, evidence and limitations so the owner can assess them.
- [The original PRD](docs/PRD.md) is the primary product specification. Preserve its bytes; propose clarifications separately. Distinguish mandatory requirements, proposed targets, assumptions, recommendations and measured results.
- Authorisations to date cover requirements clarification, public-source research, detailed reproducible AI experiment design/documentation and the now-completed H01–H12 local synthetic contract harness. The harness approval was a narrow exception: it does not authorise AI/model/image execution. Experimental boundaries are Nivi-style draping, cotton/silk and a small diverse consenting-adult group; a single on-the-spot undraped photograph remains the primary commercial objective, and extra views are optional experimental comparisons. Slower/lower-resolution diagnostics are permitted in research; commercial latency and realism requirements remain unchanged. Data collection, AI experiment execution, installation/downloads, paid resources, application/backend implementation, permanent stack and production readiness remain gated.
- Explicit owner instructions take precedence over generic skills and templates. Record consequential instruction changes and conflicts in [traceability](docs/TRACEABILITY.md); never silently weaken requirements.

## Mandatory engineering rules

1. Never skip development stages, prerequisites, intermediate steps or verification procedures. Research precedes architecture; architecture precedes implementation; implementation precedes optimisation; evidence precedes commercial claims.
2. Break each task into small, sequential, independently verifiable steps. Identify and verify each step's prerequisites before starting it.
3. Validate every implementation through relevant tests, inspections and actual execution before proceeding. Never assume generated code works because it appears correct. Documentation changes require source coverage, consistency, link and readback inspections; they do not justify claiming application tests passed.
4. If verification fails, stop the failed step and dependent work. Record the failure, investigate the root cause, resolve it and repeat the relevant verification. Independent work may continue only when its prerequisites do not depend on that failure.
5. Never hide errors, bypass failing tests, use silent workarounds or label incomplete work completed. Report unavailable tools and tests honestly; an unavailable check is not a pass.
6. Maintain [the progress checklist](docs/PROGRESS.md) with prerequisites, completion evidence, test/inspection results, unresolved issues and dependencies. No dependent stage starts before its prerequisite gates have passed.
7. Require independent subagent review at critical checkpoints when available. Review source evidence and resolve findings before closing a checkpoint; agreement or majority vote is not verification.
8. Prioritise correctness, security, reliability and maintainability over speed. Use the simplest justified design, modular boundaries, reproducible environments and reviewed dependencies. Document technical debt and rollback implications.
9. Preserve customer identity, skin tone, natural appearance and body proportions; actual saree design and textile characteristics; realistic draping and photography; and the 5–7 second end-to-end goal. Never trade essential fidelity for speed or invent verified textile details, research, benchmarks or commercial readiness.

## Approvals and data boundaries

- Obtain explicit, scoped owner approval before changing product requirements; choosing a permanent stack; making significant architecture or security/privacy-policy decisions; installing tools or dependencies; downloading models or datasets; using paid APIs/cloud resources; introducing or connecting external services; granting/changing permissions; deploying infrastructure; deleting or replacing existing work outside authorised edits; or committing/pushing code.
- Before any proposed model, dataset or dependency download, estimate download, extraction, cache, environment, runtime-memory and storage requirements; identify licences, costs and cleanup/recovery needs. Obtain approval before downloading.
- Prepare concrete, reviewable proposals before requesting approval. Group related decisions into meaningful checkpoints; do not ask again for routine work already authorised. Approval for a proposal, documentation or tool discovery does not approve implementation, spending or new connections.
- Never send proprietary source, customer photographs, credentials, private datasets or sensitive project information to an unapproved service. Tool availability, a plugin tag and permissive app settings do not authorise sensitive uploads or authentication changes.
- Never commit secrets, customer photographs, private datasets or sensitive information to Git. Do not place them in logs, public links, reviews or diagnostic reports. Use synthetic/redacted evidence where possible.
- Customer data requires informed consent, least privilege, minimisation and verified deletion. Training use requires separate explicit consent. Retention, supported ages and other unresolved policies require owner decisions, not agent defaults.
- Use [the tool register](docs/TOOLS.md) for permitted purposes, readiness, data boundaries and pending approvals. Do not install redundant integrations or silently use an external fallback when a required tool is unavailable.

## Multi-agent obligations

- Delegate engineering work packages and significant decisions to the relevant specialists; activate only roles needed for the current stage. The lead coordinates and integrates rather than duplicating work.
- Every assignment states its source requirements, stage, prerequisites, scope, owned paths, permitted operations, prohibited actions, expected evidence and review gate. Subagents read this file and the relevant linked documents; they cannot expand authorisation.
- Give different writers non-overlapping paths. Reviewers inspect independently and do not approve their own work. Use evidence-based adversarial challenge, alternatives and explicit dissent; do not manufacture conflict or select by vote.
- If real subagents are unavailable, disclose that fact and use structured specialist reviews as requested by the owner. Label the lack of independent review, never impersonate agents, and present any unresolved critical checkpoint before dependent implementation.
- Record significant disagreements, their evidence and resolution or required owner decision. The owner retains major decisions even when reviewers agree.

## Required reading

- All work: [PRD](docs/PRD.md), [workflow](docs/ENGINEERING_WORKFLOW.md), [progress](docs/PROGRESS.md), [traceability](docs/TRACEABILITY.md).
- Requirements: [requirements analysis](docs/REQUIREMENTS.md). Architecture/backend/security proposals: [foundation proposal](docs/FOUNDATION_PROPOSAL.md).
- AI feasibility and evaluation: [research plan](docs/RESEARCH_PLAN.md), [detailed experiment protocol and its specifications](experiments/EXPERIMENT_PLAN.md). External tools and documentation: [tool register](docs/TOOLS.md), including the Context7 lookup rules in the workflow.
- Repository and hardware evidence: [assessment](docs/ASSESSMENT.md). Treat observations as dated snapshots, not enduring capabilities or benchmark results.
