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
