# Local saree try-on MVP

The 2026-12-07 implementation brief prioritises visual fidelity for this first MVP. The original PRD, commercial latency target and frozen EXP-0.1 stay authoritative for their original scope. The local application is for workflow and provider integration checks. The approved H01–H12 synthetic research harness remains independent at `experiments/harness/`.

## Run the demo

From the workspace root in PowerShell, use the existing Python 3.13.5 environment with Pillow (verified locally at 11.1.0):

```powershell
$env:MVP_PROVIDER = 'demo'
$env:MVP_ENABLE_LIVE = '0'
python -B -m mvp.server
```

Open **http://127.0.0.1:8000** on this computer. Use **Use demo images**, select Nivi, then **Generate preview**. Download the clearly marked fixed illustration and select **Clear session** to discard the page's inputs and preview. The demo validates the two inputs and returns a sample illustration independent of their contents. A download the user chooses to save remains on their device. Use `--port 8001` if needed and open the exact address the server prints. Stop with Ctrl+C. The display adapts to desktop and tablet viewport sizes. The loopback server is for a browser on the same computer.

### Check the local connection

Run `Invoke-RestMethod http://127.0.0.1:8000/api/status` from another PowerShell window. The current server returns `mode`, `ready`, `message`, `provider_name` and `notice`. A prior server process can keep serving an old response after files change. **Restart needed** means the status request reached a server but its response is incompatible. Stop the old MVP from its terminal and start this copy from the workspace root. **Offline** means the app could not get a successful status response. Check that startup printed its loopback address and open that exact URL in the browser.

The server listens on `127.0.0.1` and requires matching Host and Origin headers. Use the numeric address it prints. Serve the UI and API from that same address and port. The API has no cross-origin allowlist.

## Render security

The explicit `MVP_DEPLOYMENT_MODE=render` profile binds to `0.0.0.0` using Render's `PORT`. Startup requires the default `RENDER_EXTERNAL_HOSTNAME`, the shared access password, and either `demo` with `MVP_ENABLE_LIVE=0` or `genlook` with `MVP_ENABLE_LIVE=1` and a usable server-side key. Startup checks the key's format locally. Render terminates TLS and forwards HTTP to the service. The app checks the canonical Host and a single HTTPS proxy scheme header, and generation requires a single exact HTTPS Origin. The normal Fetch Metadata and request validation still apply. [Render proxy behavior](https://render.com/tutorials/web-service-vs-static-site/web-services) · [Deployment settings](../README.md#authenticated-render-demo)

All HTTP routes require Basic authentication. The application checks credentials before reading an upload and requires explicit hosted-upload consent before decoding either image. The browser sends the credential through its built-in authentication prompt. Application logs omit request paths, headers and bodies. Responses use `no-store`, and uploads and results stay in request memory. The default Render TCP probe checks the listener without an HTTP endpoint.

The hosted service is for approved operators and approved test fixtures. Demo returns the bundled illustration. In Genlook mode, consent names both Render and Genlook, and a successful response contains the validated provider image. The app keeps image buffers in request memory. Genlook's account retention applies after the transfer.

The browser allows one active generation and stops waiting for Genlook after 120 seconds. The server retains the existing best-effort 90-second Genlook exchange budget. Hosted Genlook blocks matching normalized images and reference details for five minutes from the start of an attempt, including failed or timed-out attempts. The server keeps at most 256 keyed fingerprints in process memory and retains no image bytes in that guard. It is cleared on restart and is local to each instance. Before deliberately trying again after a timeout or disconnect, check the Genlook dashboard for the first request. Insufficient credits return an error with a balance check instruction. A failed generation leaves the preview empty. [Genlook errors](https://genlook.app/docs/tryon-api/errors)

## Boundaries and technology

A single Python standard-library HTTP server serves plain HTML/CSS/JavaScript and a fixed same-origin JSON interface. Pillow decodes only JPEG/PNG under encoded bytes, edge and pixel limits, normalises orientation and creates clean bounded image bytes. The app uses at most two uploaded images, 7,000,000 bytes each, up to 4096 pixels per edge and 12 megapixels per file. It rejects unsupported file formats, extra images and drapes, malformed requests, unexpected browser origins and unsupported/oversized inputs. The server uses one active connection and has explicit body and outbound timeout handling. This is a local task server, with no DB, queue, customer account or cloud storage.

Upload, normalization and response bytes are request-scoped in memory. Static artwork is repository-owned, fabricated and distinct from uploads. The server creates no upload or result temp file, does not log request contents or credentials, and instructs clients not to cache responses. The page uses in-memory file handles and revocable preview URLs. Reset aborts the browser request and removes all page references. A provider request already accepted may continue and incur charges. Timing guards are best effort, with socket timeouts and elapsed checks on body reads. They are not proof of a provider cancellation or strict DNS/TLS/header wall-clock deadline. Requests are not automatically retried.

The MVP uses JPEG quality 95 for normalised inputs and strips metadata/colour profiles. Non-sRGB colour can shift and fine textile detail can change after re-encoding. Alpha is flattened onto white. Format allowlists and decoder pre-screening are defence in depth. The existing Pillow build is for this bounded local demo and fabricated test inputs. Before accepting real participant or untrusted images, obtain approval for a reviewed supported codec/dependency build and data handling and repeat decoder, lifecycle and quality verification. [Pillow advisories](https://github.com/python-pillow/Pillow/security)

## Provider selection and credential setup

Select `demo`, `genlook` or `vertex` on the server with `MVP_PROVIDER`. Demo is the default. External generation requires valid server configuration, `MVP_ENABLE_LIVE=1` and separate approval for the image transfer and any charges. The server returns the provider name, notice, readiness and setup hint to the browser. Before external processing, the browser asks the operator to confirm permission to send both images. The server checks the selected mode and requires `consent: true` before dispatch. Obtain informed consent before processing participant or customer data.

| Provider | API, inputs and fit | Public list cost checked 2026-12-07 |
|---|---|---|
| Google Cloud Virtual Try-On | `virtual-try-on-001:predict` at a regional Google Cloud Agent Platform (Vertex AI) publisher endpoint, using OAuth bearer. Two inline JPEG/PNG inputs, 7 MB max per file, one requested prediction. No Cloud Storage destination. Documentation has no dedicated Nivi selector, so the UI discloses this and the adapter sends only the two images. [Guide](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/generate-virtual-try-on-images), [model limits/regions](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/vto/virtual-try-on-001) | **$0.06 per output image**. [Pricing](https://cloud.google.com/model-garden/pricing) |

At live approval, recheck provider capability, region, billing, transfer, retention and permission for the intended data. Vertex testing has used mocked responses. Identity, exact fabric detail, natural saree draping, realism, runtime and cost per acceptable output remain unverified.

### Genlook offline setup

From the workspace root in PowerShell 7, select Genlook and keep live execution disabled. If you already have an approved test key, enter it at the masked prompt. The key is held in the server process environment.

```powershell
$env:MVP_PROVIDER = 'genlook'
$env:MVP_ENABLE_LIVE = '0'
$env:GENLOOK_API_KEY = Read-Host -MaskInput 'Genlook API key'
python -B -m mvp.server
```

Open **http://127.0.0.1:8000** and verify that Genlook shows a setup state with generation disabled. The masked prompt is optional for offline checks. After separate approval for a live request and the use of approved test fixtures, stop the server, set `MVP_ENABLE_LIVE` to `1` and restart. The consent control still applies to every generation. Stop the server after the approved test, restore `$env:MVP_ENABLE_LIVE = '0'` and clear the key with `Remove-Item Env:GENLOOK_API_KEY`.

### Genlook request and result handling

The server sends the normalized customer JPEG directly to Genlook with `crop=false` to request the original framing. It then submits the temporary image ID with the normalized undraped saree JPEG as multipart bytes for a one-shot product. It polls generation status within a best-effort 90-second diagnostic budget covering the full provider exchange. The project retains its 5–7-second end-to-end target. The adapter makes one generation submission per request. After a timeout, check the Genlook dashboard before submitting again, since the remote job may still complete and use a credit. [Customer image upload](https://genlook.app/docs/tryon-api/endpoints/upload-image) · [Try-on request](https://genlook.app/docs/tryon-api/endpoints/create-try-on) · [Generation status](https://genlook.app/docs/tryon-api/endpoints/generation-status)

The Genlook request uses the documented product description to ask for preservation of the visible textile and the person's appearance. **Saree reference details** lets an operator add only garment details verified in the selected photograph. Leave unknown fields blank. Select an absent border only when the whole corresponding edge is visible, and identify the physical edges relative to the pallu as prompted. Replacing the saree resets its details, and changing a detail requires renewed consent. Genlook receives the existing image inputs and a bounded description. Exact fidelity still requires review against the reference. [Product description contract](https://genlook.app/docs/tryon-api/endpoints/create-try-on)

The server allows HTTPS result URLs on two exact hosts: `storage.googleapis.com`, shown in the API documentation, and `genlook-cabin.storage.googleapis.com`, observed on the completed generation in Genlook's dashboard. The API key stays on requests to the Genlook API, and the result fetch rejects redirects. It accepts bounded JPEG or PNG responses and validates them with the existing image decoder before returning a same-origin preview. The local app keeps its copies of uploads and results in memory. [Generation status](https://genlook.app/docs/tryon-api/endpoints/generation-status)

Genlook retains uploaded customer images and results under the account's configured retention, which defaults to seven days. Genlook documents a seven-day default lifetime for the one-shot garment product. Reset clears the local session. A remote request may still complete, and targeted provider deletion requires a linked external user ID. This MVP relies on the account's expiry settings. Review retention and deletion before approving participant or customer uploads. [Privacy policy](https://genlook.app/privacy#5-data-retention) · [Product lifetime](https://genlook.app/docs/tryon-api/products) · [Customer deletion](https://genlook.app/docs/tryon-api/endpoints/delete-customer)

The official API describes general virtual try-on. A dedicated Nivi control, identity and body preservation, exact textile fidelity, and end-to-end latency on the saree workflow remain unverified. [Genlook developer documentation](https://genlook.app/developers)

### Genlook error diagnostics

On an upstream HTTP failure, the server console records the stage (`customer_upload`, `try_on_submission`, `generation_poll` or `result_download`), the upstream HTTP status, and a recognized Genlook error code or `UNKNOWN`. If a status response reports a failed generation, the diagnostic records its recognized failure code and `upstream_status=unknown`. Extraction is limited to Genlook JSON with a declared length of at most 4,096 bytes and at most 250 ms within the remaining request budget. Chunked, compressed and unbounded bodies are skipped. Storage error bodies, raw provider messages, headers, signed URLs, keys and image data stay out of the diagnostic record. The browser displays locally defined guidance using the existing error slot.

### Vertex after live approval

Choose the approved Google Cloud project with billing and the Vertex AI API enabled. The operator needs permission to invoke publisher model predictions. Choose a supported and approved region. For this local adapter use a short-lived OAuth access token, for example one obtained with a separately approved and configured Google Cloud CLI sign-in. Replace both placeholders in the following setup. Restart the app with a fresh token after expiry. [Google REST authentication](https://cloud.google.com/docs/authentication/rest)

```powershell
$env:MVP_PROVIDER = 'vertex'
$env:GOOGLE_CLOUD_PROJECT = '<approved-project-id>'
$env:GOOGLE_CLOUD_LOCATION = '<approved-supported-region>'
$env:GOOGLE_CLOUD_ACCESS_TOKEN = (gcloud auth print-access-token)
$env:MVP_ENABLE_LIVE = '1'
python -B -m mvp.server
```

The [.env.example](../.env.example) is a variable reference with blank credential values. The app reads the process environment. Close the shell after use to discard its credential variables. Missing credentials, invalid settings or disabled live access show a setup state and reject generation without fallback to demo.

### Adding a provider

The server-side [`Provider` contract](../mvp/providers.py) is the extension point for adapters. An adapter receives the two normalized image buffers and returns image bytes with their media type. The server applies the existing provider configuration, consent and output validation checks.

## Repeat checks

```powershell
python -B -m unittest discover -s tests/mvp -v
python -B -m unittest discover -s tests/experiment_contract -v
node --test tests/mvp/test_frontend.js
```

The MVP tests use fabricated image bytes and mocked provider responses, plus local HTTP calls. Running the HTTP tests requires permission to connect to a loopback listener. Live inference, data custody and paid operation remain separate approval gates. See [progress and evidence](PROGRESS.md).

### Offline Playwright workflow

Start the browser fixture on its own loopback port. It uses the real MVP and Genlook adapter with a mocked transport, a fabricated key, and a deterministic success followed by a provider error.

```powershell
python -B -m tests.mvp.playwright_server --port 8001
```

Run the exported `runMvpFlow(page, { baseUrl, personPath, sareePath })` from the [Playwright workflow](../tests/mvp/playwright_flow.js) in a local Playwright session. Pass `http://127.0.0.1:8001/` and two approved local JPEG or PNG paths. The workflow checks the mock-server notice before uploading, uses a disposable page, verifies consent, both previews, generation, download, error display and clearing the session, then closes the page. Restart the fixture before retrying an interrupted workflow and stop it when finished. Keep photo paths out of source, traces and screenshots.

Add `--require-reference-notes` to the fixture command and `referenceNotes: true` to the flow options to verify that photo-detail selections reach the mocked Genlook multipart product description. This is a request-path test and makes no provider call.

For private visual comparison, run `python -B -m mvp.fidelity.comparison --help`. Supply the same saree reference and operator-verified genuine generation files. The viewer keeps the files local and distinguishes provider timing from browser timing. If a candidate file is unavailable, it leaves that panel pending.

## Optional saree fidelity screening

[`mvp.fidelity`](../mvp/fidelity/evaluator.py) compares local, decoded RGB textile patches. It is a standalone experimental API. Generation, consent and browser delivery continue through the existing route. Start with the [fabricated controls and corruptions](../tests/fidelity/fixtures.py).

```powershell
python -B -m unittest discover -s tests/fidelity -v
```

Construct `RegionPair` records for `edge_a`, `edge_b`, `body`, `pallu` and `pleat`, then call `evaluate(reference_rgb, generated_rgb, pairs)`. Pass caller-decoded, detached Pillow RGB images. Each `Crop` uses half-open pixel coordinates and optional counterclockwise quarter turns. For edge strips, place the physical outer edge at the top with the textile interior below it. Identify edges relative to the pallu, then match the same visible length and physical depth in both photos. Use a readable body pair to corroborate that the inside of each strip is body fabric. Mark `registered=True` only when region identity, local scale, orientation and capture quality are verified. Set `colour_calibrated=True` only with comparable colour and exposure evidence. Omit hidden regions. Keep annotated boxes inside fabric, away from the body, blouse, background and fold shadows.

The report contains an outcome, category scores, reason-coded findings with both image boxes, and measured region comparisons. `100` means the assessed category passed these screening checks, `50` means complete measured evidence raised a warning, and `0` means a rejection. `None` means insufficient evidence to score. Any unassessed category blocks an overall pass. Category scores are an ordinal screening scale with synthetic thresholds. Registered-patch differences can still be caused by residual warp, lighting, aliasing or compression. Fine or low-contrast borders and motifs can be missed. The harness measures visible texture contrast, and physical fabric composition or true drape remain outside its measurements. [Evaluation correspondence and calibration](../experiments/EVALUATION_SPEC.md#supporting-measurements-and-timing)

[`build_conditioning_brief`](../mvp/fidelity/conditioning.py) can draft an optional description from human-reviewed reference observations. It describes absent borders or motifs only for fully readable source regions and leaves unknown observations in the review record. A future approved generation comparison needs the identical input bytes and settings, blinded ratings on common mapped regions, and separate counts for lost visibility, failed outputs and latency. The draft helper has made zero requests and its effect on generated fidelity has not been measured. [Genlook request schema](https://genlook.app/docs/tryon-api/endpoints/create-try-on) · [Visual garment conditioning in IDM-VTON](https://arxiv.org/abs/2403.05139)

Edge evidence now reports depth, offset, and coverage across eight lanes of the strip. Weak, displaced, interrupted, or lighting-like bands can require review. The optional motif-size comparison requires at least two uniquely matched complete chromatic components under verified local scale. Its warnings describe visible size or occupied-pixel differences. A textured fibre, repeated motif and physical deformation can produce similar pixel evidence. Set `RegionPair.visibility` to `partial`, `occluded` or `unavailable` when either side lacks full evidence. The evaluator also abstains if substantially the same crop is assigned to pallu and pleat.

### Blind human annotation

1. Keep the consent and provenance record in restricted local storage. Present pseudonymous pair IDs, independently reviewed geometry and comparable viewing conditions. Keep disjoint physical edge, body, pallu and pleat identities even when folds bring them near one another.
2. Assign independent human reviewers. Tell them which image is the reference, but hide provider and arm metadata, prior scores, peers' observations and the evaluator's results. Each reviewer records per-image `PanelObservation` records inside an `IndependentReview`. Only geometry, visibility and capture-quality flags go to `evaluate`.
3. For each edge record presence, attachment, colour, width as a fraction of comparable local depth, and continuity. For body, pallu and pleat record observed artwork, motif density, occupied cells of the canonical 3×3 grid, size as a fraction of matched span, and visible texture. Record main and contrast colours per region. Omit any field without sufficient evidence. Hidden cloth cannot establish absence.
4. Lock each review before reconciliation. [`reconcile_reviews`](../mvp/fidelity/annotation.py) requires at least two distinct reviewer records for the exploratory comparison and returns per-field agreement or abstention. A reviewer ID alone supplies no evidence of independence. The frozen study retains its separate three-reviewer and adjudication requirements. Compare locked human findings against the evaluator per region and category. Report disagreements, missing visibility and unscored fields alongside any error counts. [Frozen review procedure](../experiments/EVALUATION_SPEC.md#independent-human-review-and-anchored-rubric)

Run the [fixed synthetic challenge matrix](../tests/fidelity/test_challenge_matrix.py) with `python -B -m tests.fidelity.test_challenge_matrix`. Its truth labels stay in the tests. It counts warnings separately for controls and planted changes. [Measured results and missing real evidence](PROGRESS.md#parallel-fidelity-evaluation)

### Run the local fidelity workbench

From the project root in PowerShell, create a fabricated image pair and open it with its geometry. Select **Run evaluation** to see the planted extra border and export the report. The command also writes the evaluator's actual result to `report.json`.

```powershell
$demo = Join-Path $env:TEMP ('saree-fidelity-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
python -B -m mvp.fidelity demo --directory $demo
python -B -m mvp.fidelity gui (Join-Path $demo 'reference.png') (Join-Path $demo 'generated.png') --geometry (Join-Path $demo 'geometry.json')
```

Run `python -B -m mvp.fidelity gui` to choose a different consented local pair. Drag region boxes, use **100%** and the scrollbars to inspect oriented original pixels, and mark registration, lighting, and visibility only where supported. Export geometry for reuse with the exact same ordered image pair. The **Blind review handoff** saves only the pair ID and pending status. Provide the reviewer the exact images through approved local storage and share a separate geometry file only when needed. Keep human labels and private reports out of the repository.

Open a separate reviewer window. Use a distinct reviewer number and file for each reviewer. **Save / revise review** writes validated labels, confidence and explanations. **Reopen saved review** reloads the current revision. **Export saved labels** writes the structured labels to a new JSON file. Region boxes can be exported separately from labels. Neither the review window nor its label file carries the evaluator's results.

```powershell
python -B -m mvp.fidelity review (Join-Path $demo 'reference.png') (Join-Path $demo 'generated.png') --geometry (Join-Path $demo 'geometry.json') --reviewer 1 --review-file (Join-Path $demo 'review-1.json')
```

For a headless run, replace `gui` in the first example with `evaluate`. The command prints category evidence, confidence, warnings and abstentions as JSON. `--output` writes to a new JSON file. `save-review` and `export-review` support scripted label persistence. `evaluate --review-file … --reviewer …` reports the local review's status independently of the evaluator. Use `python -B -m mvp.fidelity --help` for all commands. The program evaluates one local pair at a time. A submitted human review is separate from formal study adjudication.

### Manage a local validation dataset

Use **Datasets** in the local workbench or run `python -B -m mvp.fidelity dataset`. Create a **real** or **synthetic** manifest outside Git and choose **Add pair** for each ordered reference/generated image pair. Enter the split and record verified consent and provenance for real images. The manifest refers to existing files. **Check status** detects missing, invalid, or changed files. **Edit pair** attaches separately exported region geometry. **Remove entry** leaves originals and review history in place.

Select a pair and open **Blind review** with a distinct pseudonymous reviewer number. Enter regional facts and **Edit category labels**, then save. Repeating a save creates an immutable revision. Importing an exported review checks the exact ordered image pair. Use **Metrics** to evaluate one split and **Failure gallery** to open a selected case locally. Use distinct garments and participants across calibration and holdout where feasible. Exact-byte duplicates are blocked across the active manifest, but re-encoded photos and shared participants still need human curation. Keep calibration examples out of later holdout runs.

The report compares firm evaluator decisions with agreed, assessable category labels from at least two independent reviewers. Blank drafts do not contribute. Low-confidence category opinions remain unassessable, and warnings, abstentions, and missing predictions are counted separately. Precision, recall and F1 are conditional on firm comparisons. The coverage and positive detection rates show where uncertainty reduces usable comparisons. Subgroups with fewer than five distinct firm comparisons receive no rank. Exported reports contain local identifiers and evidence but omit image paths, reviewer IDs and private notes. **Open report** displays a validated saved snapshot.

```powershell
$validation = Join-Path $env:TEMP ('saree-validation-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
python -B -m mvp.fidelity dataset-demo --directory $validation
python -B -m mvp.fidelity dataset --manifest (Join-Path $validation 'dataset.json')
python -B -m mvp.fidelity dataset-evaluate (Join-Path $validation 'dataset.json') --split holdout --output (Join-Path $validation 'holdout-report.json')
```

The demo contains four fabricated pairs and zero human reviews. It exercises registration, split selection, evaluation and report export. No evaluator threshold was tuned for Phase 2. [Measured Phase 2 evidence](PROGRESS.md#phase-2-dataset-validation)
