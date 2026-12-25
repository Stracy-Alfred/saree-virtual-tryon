# Saree virtual try-on

Saree virtual try-on MVP for physical retail evaluation. Actual customer and on-the-spot undraped saree photographs are core inputs. Identity, body proportions, garment fidelity, privacy and photographic realism are essential. The target is 5–7 seconds end to end.

The loopback web MVP supports two uploads, Nivi selection, consent, generation, download and reset. Demo mode returns a labelled illustration. In Genlook mode, the server attaches preservation instructions and optional operator-confirmed saree details to the uploaded reference. Exact textile fidelity and the commercial latency target require real-image validation. [Genlook request contract](https://genlook.app/docs/tryon-api/endpoints/create-try-on)

## Run on Windows

For a fresh handover checkout, clone the feature branch.

```powershell
git clone --branch feature/saree-fidelity-harness https://github.com/Stracy-Alfred/saree-virtual-tryon.git
Set-Location saree-virtual-tryon
```

From the repository root, use Python 3.13 with the demo dependency in [requirements.txt](requirements.txt). The handover environment uses Python 3.13.5 and Pillow 11.1.0. For an approved fresh setup, create a virtual environment and install the pin with these commands.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Use the tested `python` environment or replace `python` below with `.\.venv\Scripts\python.exe`.

```powershell
$env:MVP_DEPLOYMENT_MODE = 'local'
$env:MVP_PROVIDER = 'demo'
$env:MVP_ENABLE_LIVE = '0'
python -B -m mvp.server --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000), click **Use demo images**, then generate, download and clear the session. The server checks the exact numeric loopback host and origin. Stop it with Ctrl+C before switching providers.

## Approved Genlook session

Use an existing Genlook trial account and confirm the credit source and auto-reload setting in its dashboard. The balance endpoint reports an aggregate balance. Use only owner-approved, consented image pairs and authorized credits. This PowerShell 7.1+ example keeps an existing credential in the server process environment for the session. [PowerShell masked input](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/read-host)

```powershell
$env:MVP_DEPLOYMENT_MODE = 'local'
$env:MVP_PROVIDER = 'genlook'
$env:MVP_ENABLE_LIVE = '1'
if (-not $env:GENLOOK_API_KEY) {
    $env:GENLOOK_API_KEY = Read-Host 'Existing Genlook credential' -MaskInput
}
try {
    python -B -m mvp.server --port 8000
} finally {
    Remove-Item Env:GENLOOK_API_KEY -ErrorAction SilentlyContinue
    $env:MVP_ENABLE_LIVE = '0'
    $env:MVP_PROVIDER = 'demo'
}
```

Upload both photos and, if useful, enter only saree details you can verify from the reference. Leave uncertain fields blank. Confirm consent before clicking **Generate preview**. If the provider times out, check the Genlook dashboard for the submitted job before trying again. The app reads process variables directly. [Environment variable reference](.env.example) · [Provider guide](docs/MVP.md)

For a private comparison, run `python -B -m mvp.fidelity.comparison --help` and pass the original saree and genuine output paths. The viewer accepts an omitted candidate and displays it as pending. Keep the photographs and any comparison evidence outside the checkout.

## Verification

```powershell
python -B -m unittest discover -s tests/mvp -q
python -B -m unittest discover -s tests/fidelity -q
python -B -m unittest discover -s tests/experiment_contract -q
node --test tests/mvp/test_frontend.js
```

Node is needed for the frontend tests. The fidelity desktop views need Tkinter and an interactive desktop. The pinned Pillow version reproduces the handover tests with trusted fixtures. Review current decoder advisories, choose a patched build and rerun the tests before allowing untrusted uploads. [Pillow security advisories](https://github.com/python-pillow/Pillow/security/advisories)

## Private hosted demo

Use an existing owner-approved Linux VM with an SSH account and Python 3.13. The same Python process serves the page and its API. GitHub Pages serves static files, so this handover needs a Python host. The VM configuration is prepared for private access through SSH. A deployed URL has yet to be verified. [GitHub Pages documentation](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages)

Place the reviewed checkout at `/opt/saree-virtual-tryon` on the VM with a `.venv` containing the demo requirements. Install the [demo-only systemd unit](deploy/saree-mvp.service) after reviewing it on the target. Keep port 8000 closed to inbound network traffic.

```sh
cd /opt/saree-virtual-tryon
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
sudo install -m 0644 deploy/saree-mvp.service /etc/systemd/system/saree-mvp.service
sudo systemd-analyze verify /etc/systemd/system/saree-mvp.service
sudo systemctl daemon-reload
sudo systemctl start saree-mvp.service
curl --fail http://127.0.0.1:8000/api/status
```

From the operator workstation, stop any local app on port 8000 and open the tunnel using an authorized SSH destination:

```powershell
$vm = 'operator@approved-vm.example'
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8000:127.0.0.1:8000 $vm
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000). The port is the same on both sides to preserve the app's Host check. The supplied unit runs the offline demo, which binds to loopback. Its additional network policy requires systemd and kernel support for cgroup eBPF. A publicly accessible deployment requires a separate security and operating review. [OpenSSH forwarding](https://man.openbsd.org/ssh#-L) · [systemd network controls](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html#IPAddressAllow=)

## Authenticated Render Demo

After deployment approval, configure a Render **Web Service** using the repository root and the `feature/saree-fidelity-harness` branch. Select the **Python 3** runtime and **Free** instance for this demonstration. Keep **Auto-Deploy** off and leave **Health Check Path** blank to use Render's default TCP check. Use the assigned `onrender.com` hostname. [Render web services](https://render.com/docs/web-services) · [Free tier](https://render.com/docs/free) · [Health checks](https://render.com/docs/health-checks) · [Automatic deploys](https://render.com/docs/deploys#automatic-deploys)

**Build command**

```sh
python -m pip install --only-binary=:all: --require-hashes -r deploy/render-requirements.txt && MVP_DEPLOYMENT_MODE=local MVP_PROVIDER=demo MVP_ENABLE_LIVE=0 GENLOOK_API_KEY= python -B -m unittest discover -s tests/mvp -q
```

**Start command**

```sh
python -B -m mvp.server
```

| Environment variable | Value |
|---|---|
| `PYTHON_VERSION` | `3.13.18` |
| `MVP_DEPLOYMENT_MODE` | `render` |
| `MVP_PROVIDER` | `demo` |
| `MVP_ENABLE_LIVE` | `0` |
| `MVP_RENDER_PASSWORD` | Store a unique, randomly generated 48-character alphanumeric password in Render. The server accepts 32–128 characters from letters, digits, underscores and hyphens. |
| `PORT` and `RENDER_EXTERNAL_HOSTNAME` | Use the values supplied by Render. Leave both at their platform defaults. |

The hosted install uses a separate [hashed Pillow pin](deploy/render-requirements.txt) and runs the MVP checks during the build. Open the assigned **HTTPS** URL and sign in through the browser prompt as `demo`. Share the password with approved operators through your password manager. Leave all AI-provider credentials unset. Use the supplied demo illustrations or approved fabricated fixtures and confirm permission before submitting the images. [Render TLS](https://render.com/docs/tls) · [Environment defaults](https://render.com/docs/environment-variables) · [Python version](https://render.com/docs/python-version) · [Pillow release](https://pypi.org/project/pillow/13.0.0/)

After an approved deployment, verify that a fresh browser prompts for credentials, an unauthenticated API request is denied, and an authorized operator can load the sample images, confirm consent, generate the labelled illustration, download it and clear the session. Confirm `/api/status` reports Demo, HTTP redirects to HTTPS at Render, and the service logs contain no credentials or image data. Pause the service if any check fails. The shared password and single-request server scope this setup to a private-access demonstration. Use a separate production and data-handling review before accepting customer photographs. [Hosted request controls](docs/MVP.md#render-security)

### Enable Genlook on Render

For a later approved manual rollout, use the same authenticated service, build/start commands, and default TCP health check. Keep Auto-Deploy off and use one instance. In the service's **Environment** settings, add the approved Genlook key and change both provider settings together. Choose **Save only** to keep the current deployment running. Then manually deploy the approved feature-branch commit that supports Genlook. [Render environment settings](https://render.com/docs/configure-environment-variables#setting-environment-variables) · [Manual deploys](https://render.com/docs/deploys#manual-deploys)

| Environment variable | Hosted Genlook value |
|---|---|
| `MVP_DEPLOYMENT_MODE` | `render` |
| `MVP_PROVIDER` | `genlook` |
| `MVP_ENABLE_LIVE` | `1` |
| `GENLOOK_API_KEY` | Approved key entered in the service's server environment |
| `MVP_RENDER_PASSWORD` | Existing shared access password for username `demo` |
| `PYTHON_VERSION` | `3.13.18` |
| `PORT`, `RENDER_EXTERNAL_HOSTNAME` | Render-supplied defaults |

Verify the authenticated `/api/status` reports `genlook` and `ready: true`. Before a separately approved live smoke test, verify the account balance, billing and retention, and permission for the test images to reach both Render and Genlook. After a timeout, disconnect, or duplicate warning, reconcile the original job in the Genlook dashboard before resubmitting. To return to Demo during an approved rollout, set `MVP_PROVIDER=demo` and `MVP_ENABLE_LIVE=0`, remove the Genlook key, and deploy the updated settings. [Genlook request and data handling](docs/MVP.md#genlook-request-and-result-handling)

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

Review the provider, codec dependency and data handling before piloting with store customers.
