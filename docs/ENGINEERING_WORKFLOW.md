# Engineering workflow

## Stages and gates

Authority: [AGENTS.md](../AGENTS.md). Product scope: [PRD](PRD.md). This workflow implements the owner's instructions; detailed designs and numerical thresholds remain proposals until approved.

| Gate | Work and prerequisite | Evidence required before dependent work |
|---|---|---|
| G0: sources and environment | Read the full active brief, PRD and existing docs; inspect workspace/Git/hardware/tools without assuming earlier state | Dated assessment, input inventory and unchanged PRD hash; record blocked checks |
| G1: requirements and foundation | G0 passed; classify requirements, exclusions, assumptions, dependencies, failures, data needs and acceptance methods | Traceability, open decisions, risk register, independent documentation review and owner's requirements decisions |
| G2: research and experimental design | G1 decisions relevant to the experiment resolved; compare public research, model/dataset licences and capture/compute options | Cited feasibility evidence, consent/licensing plan, measurable protocol and resource/cost estimates; owner approval for experimental design, downloads, services and spend before use |
| G3: bounded AI proof of concept | Approved experimental architecture and protocol; data/compute/tool prerequisites verified | Reproducible unseen-pair trials, quality/failure analysis, actual resource and full-pipeline timing records; no claim of commercial readiness |
| G4: architecture and backend foundation | Requirements and relevant feasibility evidence reviewed | Alternatives, interfaces, threat model, data lifecycle, ADR and explicit scoped owner approval; permanent stack remains open until selected explicitly |
| G5: incremental implementation | Approved scope/design and verified prerequisites | Small working increments with relevant unit/integration/failure/security tests, actual execution and independent review |
| G6: optimisation and production prototype | Correctness, essential AI fidelity and security gates passed | Repeatable quality/latency/memory/load tests under declared conditions; no quality tradeoff hidden behind faster results |
| G7: pilot and commercial release | Prototype evidence accepted; deployment/privacy/legal/business decisions resolved | PRD release tests, real-store usability/pilot evidence, operations, recovery/rollback, cost and tenancy evidence; explicit deployment approval |

These gates operationalise PRD §24; they do not replace its roadmap. Experiments need their own approved design before code. Final application architecture follows feasibility evidence. An explicitly approved, model-independent backend subset may precede completion of AI validation only after its own G1/G4 prerequisites pass and dependencies are documented. No such implementation is currently approved.

Independent research/documentation can proceed alongside other work when prerequisites are satisfied. A failed check blocks its dependent work, not unrelated authorised investigation. Do not use parallelism to bypass a gate.

## Step protocol

For every significant task, understand the requirement; identify constraints/dependencies; assign relevant specialists; research and compare alternatives; conduct adversarial review; consolidate findings; present the decision; obtain required approval; implement small increments; execute checks; review security/performance; document limitations; propose the next task.

Each increment has a progress entry containing:

1. Requirement/source IDs, owner, current stage and bounded intended change.
2. Prerequisites and actual evidence that each passed; pending approvals remain dependencies.
3. Expected result, owned files/resources, relevant tests/inspections and failure conditions, defined before changing work.
4. Execution evidence: exact operation or experiment reference, environment/time, exit status or measured result and redacted output location. Logs must exclude sensitive data.
5. Failure record when applicable: observation, investigated cause, corrective action and successful recheck. Do not retry blindly or silently replace a failing requirement/test.
6. Independent findings at critical checkpoints and disposition of each material finding.
7. Status (`not started`, `in progress`, `blocked`, `verified`), unresolved issues, dependencies and the next permitted step.

Do not mark a step verified while relevant checks are unavailable, failing or still pending. Explain why a check is inapplicable rather than calling it passed. A Markdown coverage check is evidence for documentation, not code correctness, photographic realism or regulatory compliance.

## Independent adversarial review

Use actual independent agents for relevant responsibilities: requirements/business; AI/CV research; architecture; backend/API; data; security/privacy; performance/resources; QA/reliability; infrastructure; independent review. Activate only needed roles within available concurrency; sequence dependent work and avoid duplicate exploration.

For a significant proposal, specialists provide: reasoning; alternatives; advantages/disadvantages; assumptions/dependencies; security; performance/resource/cost implications; failure scenarios; long-term maintenance; and evidence or explicit unknowns. A challenger examines the proposal against sources and failure cases. A reviewer independent of authors examines the integrated work and execution evidence.

The lead maintains path ownership, resolves factual disagreements using evidence and records remaining dissent. Majority agreement, forced unanimity and agents approving their own output do not close a gate. Escalate consequential product/architecture tradeoffs to the owner with concrete options and the exact pending approval. If agents are unavailable, disclose structured role reviews and the missing independence; do not invent review provenance.

Critical checkpoints include requirements baseline; model/data commercial licensing; experimental design and evidence; architecture/API/data lifecycle; security/privacy changes; first end-to-end implementation; quality/performance acceptance; deployment/pilot/release. Use proportional relevant review for small changes, preserving mandatory checks.

## Engineering standards

- Prefer simple modular components with documented responsibilities/interfaces. Keep the AI adapter replaceable. Introduce distributed services, queues or abstractions only for evidenced requirements.
- Before implementing a language/framework, propose naming, formatting, types, dependency/version pinning and reproducible-environment checks appropriate to it; do not install tools merely to populate a scaffold.
- Test critical success, failure, authorisation, upload, resource exhaustion, retry/cancellation, data deletion and tenant-isolation paths. Use real execution and meaningful assertions; no implementation-mirroring tests or disabled failures.
- Review generated code and dependencies; record licence/provenance, vulnerabilities and maintenance. Keep test/validation data separate from training and minimise personal data.
- Version control changes remain local until commit/push approval. Branch convention, repository visibility and source licence are owner decisions. Inspect changes for secrets and personal data before any approved publication; ignore patterns alone do not guarantee protection.
- Start CI with meaningful checks once the relevant tooling is approved; no empty green pipelines. Define deployment, migration, backup/restore and rollback verification before release. Track accepted technical debt with owner, impact and revisit condition.
- Maintain requirements, architecture/API/data, AI research/evaluation, security, tests, benchmarks and operations documentation as their stages produce evidence. Use ADRs for approved significant decisions; rejected options and unresolved decisions remain distinguishable. Do not create duplicate sources of truth or empty documents for every future concern.

## Documentation lookup with Context7

Use Context7 for library/framework/SDK/API/CLI/cloud-service syntax, configuration, migration, platform-specific debugging and setup, even when familiar. Generic programming/refactoring/review that does not depend on such APIs does not require it. Send generic public queries only, never sensitive project content. If authentication or a new connection is needed, stop that lookup and obtain approval; availability is not connection approval. Report the blocker and use a disclosed official-source fallback only when compatible with the owner's instructions.

1. Start with `resolve-library-id` using the library name and documentation task, unless an exact `/org/project` ID was supplied.
2. Choose the best exact/relevant match using description, snippet coverage, source reputation and benchmark score; use requested versions. Retry a better name/query if mismatched.
3. Use `query-docs` for one focused concept at a time; combine only when the question is how concepts interact. Answer from the retrieved documentation.
4. When available and docs leave an exact signature/default/option/error/internal behaviour unresolved, use `query-code` on an ID marked as source code. Start with `grep` (fixed strings for errors) or `definition`, then read the indicated file range. Use the requested git tag for versions and cite the file/line used. Website/llmstxt IDs are not source repositories.
5. Usually use 1–4 source calls; stop at 6. If indexing is reported, retry every 30 seconds for up to 3 minutes; those indexing calls do not count toward six. If still unavailable, report it and use retrieved docs with the limitation disclosed.

## Enforcement limits

Repository instructions are a procedural contract, not a security boundary or automatic proof of obedience. Future automated gates can check links, required fields, tests, secrets and dependency policies after appropriate tooling approval. They cannot establish complete semantic coverage, consent, licence suitability, legal compliance, realistic draping, identity/fabric fidelity or commercial value without qualified review and evidence.

Subagent independence reduces some errors but does not eliminate correlated mistakes. Approval records must identify what the owner approved and when; agent recommendations are never owner approvals. Chat context and tool metadata can change: refresh prerequisites and the tool register at the point of use. Preserve unresolved issues instead of declaring them enforceable or complete.
