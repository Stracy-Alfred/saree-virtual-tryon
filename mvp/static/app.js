"use strict";

const maxInputBytes = 7_000_000;
const genlookWaitMs = 120_000;
const genlookUnconfirmed = "The Genlook result could not be confirmed. Check the Genlook dashboard before submitting again.";
const acceptedTypes = new Set(["image/jpeg", "image/png"]);
const byId = (id) => document.getElementById(id);
const ui = Object.fromEntries([
  "mode-badge", "mode-note", "studio-form", "sample-button", "consent-row", "consent", "consent-text",
  "generate", "clear-session", "drape", "result-panel", "result-badge", "empty-state",
  "stage-message", "result-image", "result-status", "result-actions", "download", "reference-details"
].map((id) => [id, byId(id)]));

const referenceFields = Object.fromEntries([
  "body_colour", "pallu_colour", "body_motif", "body_motif_colour", "edge_a_border", "edge_b_border"
].map((name) => [name, byId(name.replaceAll("_", "-"))]));
const sareeColours = ["black", "white", "grey", "cream", "beige", "brown", "red", "maroon", "pink", "magenta",
  "orange", "yellow", "gold", "green", "teal", "blue", "indigo", "purple", "silver"];

const uploads = Object.fromEntries(["person", "saree"].map((kind) => [kind, {
  input: byId(kind),
  preview: byId(kind + "-preview"),
  verb: byId(kind + "-verb"),
  error: byId(kind + "-error"),
  file: null,
  previewUrl: null
}]));

let configuration = null;
let active = null;
let resultUrl = null;

function knownMotif() {
  const motif = referenceFields.body_motif.value;
  return Boolean(motif && motif !== "none");
}

function updateControls() {
  const busy = active !== null;
  const showDetails = Boolean(configuration?.referenceNotes && uploads.saree.file);
  ui["reference-details"].hidden = !showDetails;
  for (const field of Object.values(referenceFields)) {
    field.disabled = busy || !showDetails;
  }
  referenceFields.body_motif_colour.disabled ||= !knownMotif();
  ui.generate.disabled = busy || !configuration?.ready ||
    !uploads.person.file || !uploads.saree.file || (configuration.requiresConsent && !ui.consent.checked);
  ui.generate.textContent = busy && active.type === "generate" ? "Generating…" : "Generate preview";
  ui["sample-button"].disabled = busy;
  ui.consent.disabled = busy;
  for (const upload of Object.values(uploads)) {
    upload.input.disabled = busy;
  }
}

function setStatus(message, error = false) {
  ui["result-status"].textContent = message;
  ui["result-status"].hidden = !message;
  ui["result-status"].dataset.error = String(error);
}

function clearResult() {
  if (resultUrl) URL.revokeObjectURL(resultUrl);
  resultUrl = null;
  ui["result-image"].removeAttribute("src");
  ui["result-image"].hidden = true;
  ui.download.removeAttribute("href");
  ui["result-actions"].hidden = true;
  ui["result-badge"].hidden = true;
  ui["empty-state"].hidden = false;
  ui["stage-message"].textContent = "Your preview will appear here.";
  setStatus("");
}

function uploadCaption(kind, replace) {
  return `${replace ? "Replace" : "Choose"} ${kind} photo`;
}

function resetReferenceNotes() {
  for (const field of Object.values(referenceFields)) field.value = "";
  ui["reference-details"].open = false;
}

function setUpload(kind, file) {
  const upload = uploads[kind];
  if (kind === "saree") resetReferenceNotes();
  if (upload.previewUrl) URL.revokeObjectURL(upload.previewUrl);
  upload.file = file;
  upload.previewUrl = file ? URL.createObjectURL(file) : null;
  if (upload.previewUrl) {
    upload.preview.src = upload.previewUrl;
  } else {
    upload.preview.removeAttribute("src");
  }
  upload.preview.hidden = !file;
  upload.input.closest(".upload-card").classList.toggle("has-preview", Boolean(file));
  upload.verb.textContent = uploadCaption(kind, Boolean(file));
  upload.input.setAttribute("aria-invalid", "false");
  upload.error.hidden = true;
  upload.error.textContent = "";
}

function validateFile(file) {
  if (!acceptedTypes.has(file.type)) return "Choose a JPEG or PNG image.";
  if (file.size === 0) return "This file is empty. Choose another image.";
  if (file.size > maxInputBytes) return "This file exceeds 7 MB. Choose a smaller image.";
  return "";
}

function handleUpload(kind) {
  const upload = uploads[kind];
  const file = upload.input.files[0];
  // Keep the selected file in this session, and let the input reselect the same file.
  upload.input.value = "";
  if (!file) return;

  const error = validateFile(file);
  clearResult();
  // A rejected replacement must never silently leave the previous image eligible.
  setUpload(kind, error ? null : file);
  if (error) {
    upload.error.textContent = error;
    upload.error.hidden = false;
    upload.input.setAttribute("aria-invalid", "true");
  }
  ui.consent.checked = false;
  updateControls();
}

async function readStatus() {
  let receivedStatus = false;
  try {
    const response = await fetch("/api/status", { cache: "no-store" });
    if (!response.ok) throw new Error("status unavailable");
    receivedStatus = true;
    const status = await response.json();
    if (!status || typeof status.mode !== "string" || !/^[a-z][a-z0-9-]*$/.test(status.mode) ||
        typeof status.ready !== "boolean" || typeof status.provider_name !== "string" ||
        !status.provider_name.trim() || typeof status.notice !== "string") {
      throw new Error("invalid status");
    }
    const demo = status.mode === "demo";
    const hosted = status.upload_consent === true;
    const requiresConsent = !demo || hosted;
    if (configuration?.mode !== status.mode || configuration?.requiresConsent !== requiresConsent || !status.ready) {
      ui.consent.checked = false;
    }
    const referenceNotes = status.mode === "genlook" && status.ready && status.reference_notes === true;
    if (!referenceNotes) resetReferenceNotes();
    configuration = { mode: status.mode, ready: status.ready, referenceNotes, requiresConsent };
    ui["mode-badge"].textContent = status.ready ? status.provider_name : "Setup needed";
    ui["mode-badge"].dataset.mode = status.ready && !demo ? "live" : "local";
    ui["sample-button"].hidden = !demo || !status.ready;
    ui["consent-row"].hidden = !requiresConsent || !status.ready;
    const sharedData = referenceNotes ? "both images and any selected saree details" : "both images";
    const recipients = hosted && !demo ? `Render and ${status.provider_name}` : status.provider_name;
    ui["consent-text"].textContent = hosted && demo ? "I have permission to send both test images to the hosted Demo on Render." :
      `I have permission to send ${sharedData} to ${recipients} for this preview.`;
    ui["mode-note"].textContent = status.ready ? status.notice :
      (typeof status.message === "string" && status.message || "Provider setup is required.");
  } catch {
    configuration = null;
    resetReferenceNotes();
    ui["mode-badge"].textContent = receivedStatus ? "Restart needed" : "Offline";
    ui["mode-badge"].dataset.mode = "local";
    ui["mode-note"].textContent = receivedStatus
      ? "The status response is incompatible. Stop the old app server, run python -B -m mvp.server from this project, then reload."
      : "The local app could not be reached. Run python -B -m mvp.server from this project and open the loopback URL it prints.";
    ui["sample-button"].hidden = true;
    ui["consent-row"].hidden = true;
    ui.consent.checked = false;
  }
  updateControls();
}

function start(type) {
  const job = { type, controller: new AbortController() };
  active = job;
  updateControls();
  return job;
}

function finish(job) {
  if (active === job) {
    active = null;
    ui["result-panel"].setAttribute("aria-busy", "false");
    updateControls();
  }
}

async function loadDemoImages() {
  if (active || configuration?.mode !== "demo" || !configuration.ready) return;
  const job = start("samples");
  setStatus("Loading the illustrated demo inputs…");
  try {
    const files = await Promise.all(["person", "saree"].map(async (kind) => {
      const response = await fetch(`/demo-${kind}.png`, {
        cache: "no-store", signal: job.controller.signal
      });
      if (!response.ok) throw new Error("sample unavailable");
      const blob = await response.blob();
      const file = new File([blob], `demo-${kind}.png`, { type: "image/png" });
      if (validateFile(file)) throw new Error("invalid sample");
      return file;
    }));
    if (active !== job) return;
    clearResult();
    setUpload("person", files[0]);
    setUpload("saree", files[1]);
    setStatus("Demo inputs loaded. Generate preview to see the sample result.");
  } catch {
    if (active === job) setStatus("Demo images could not be loaded. Try again.", true);
  } finally {
    finish(job);
  }
}

async function toBase64(file) {
  const bytes = new Uint8Array(await file.arrayBuffer());
  let binary = "";
  for (let start = 0; start < bytes.length; start += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(start, start + 0x8000));
  }
  return btoa(binary);
}

function renderResult(result, mode, sentReferenceNotes) {
  if (!result || !acceptedTypes.has(result.mime) || typeof result.image !== "string" ||
      typeof result.demo !== "boolean" || result.demo !== (mode === "demo")) {
    throw new Error("The server did not return a valid preview.");
  }
  let binary;
  try {
    binary = atob(result.image);
  } catch {
    throw new Error("The preview could not be opened.");
  }
  if (!binary.length) throw new Error("The preview was empty.");
  const bytes = Uint8Array.from(binary, (char) => char.charCodeAt(0));
  resultUrl = URL.createObjectURL(new Blob([bytes], { type: result.mime }));
  ui["result-image"].src = resultUrl;
  ui["result-image"].alt = result.demo ? "Illustrated sample saree preview" : "AI-assisted saree try-on preview";
  ui["result-image"].hidden = false;
  ui["result-badge"].textContent = result.demo ? "Sample illustration" : "AI visualisation";
  ui["result-badge"].hidden = false;
  ui["empty-state"].hidden = true;
  ui.download.href = resultUrl;
  const extension = result.mime === "image/png" ? "png" : "jpg";
  ui.download.download = `saree-${result.demo ? "sample" : "preview"}.${extension}`;
  ui["result-actions"].hidden = false;
  setStatus(result.demo
    ? "This sample illustrates the workflow and was not generated from your uploads."
    : (sentReferenceNotes ? "Verified saree details were sent with the request. " : "") +
      "Compare the person, saree colour, borders, motifs and drape with your photos before using this preview.");
}

async function generate(event) {
  event.preventDefault();
  if (ui.generate.disabled || active) return;
  const { mode, referenceNotes, requiresConsent } = configuration;
  const notes = referenceNotes ? Object.fromEntries(Object.entries(referenceFields)
    .filter(([name, field]) => field.value && (name !== "body_motif_colour" || knownMotif()))
    .map(([name, field]) => [name, field.value])) : {};
  const sentReferenceNotes = Object.keys(notes).length > 0;
  clearResult();
  const job = start("generate");
  ui["result-panel"].setAttribute("aria-busy", "true");
  ui["stage-message"].textContent = mode === "demo"
    ? "Preparing the sample illustration…"
    : "Creating your preview. This may take a moment.";
  setStatus("Preview request in progress.");
  let timer;
  let timedOut = false;
  try {
    const [person, saree] = await Promise.all([
      toBase64(uploads.person.file), toBase64(uploads.saree.file)
    ]);
    if (active !== job) return;
    const payload = { person, saree, drape: ui.drape.value, mode };
    if (requiresConsent) {
      if (!ui.consent.checked) {
        throw new Error("Confirm permission before sending both images.");
      }
      payload.consent = true;
    }
    if (sentReferenceNotes) payload.reference_notes = notes;
    if (mode === "genlook") {
      job.sentToGenlook = true;
      timer = setTimeout(() => {
        timedOut = true;
        job.controller.abort();
      }, genlookWaitMs);
    }
    const response = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: job.controller.signal,
      cache: "no-store"
    });
    if (active !== job) return;
    if (mode === "genlook" && response.status === 504) throw new Error(genlookUnconfirmed);
    let result;
    try {
      result = await response.json();
    } catch {
      throw new Error(job.sentToGenlook ? genlookUnconfirmed : "The app received an unreadable response.");
    }
    if (active !== job) return;
    if (response.status === 409) {
      ui.consent.checked = false;
      await readStatus();
      throw new Error(typeof result?.error === "string" ? result.error : "Review the current processing mode.");
    }
    if (!response.ok) {
      throw new Error(typeof result?.error === "string" ? result.error : "The request failed.");
    }
    renderResult(result, mode, sentReferenceNotes);
  } catch (error) {
    if (active === job) {
      ui["stage-message"].textContent = "No preview is available.";
      setStatus(timedOut || (job.sentToGenlook && error instanceof TypeError) ? genlookUnconfirmed :
        error instanceof TypeError ? "The preview request lost its connection to the local server." :
        (error instanceof Error && error.message || "Something went wrong while generating the preview."), true);
    }
  } finally {
    if (timer !== undefined) clearTimeout(timer);
    finish(job);
  }
}

function resetSession(showStatus = true) {
  const genlookMayContinue = active?.sentToGenlook;
  if (active) active.controller.abort();
  active = null;
  ui["result-panel"].setAttribute("aria-busy", "false");
  ui["studio-form"].reset();
  setUpload("person", null);
  setUpload("saree", null);
  clearResult();
  if (showStatus) setStatus(genlookMayContinue ? "Session cleared. Check the Genlook dashboard for the submitted request." :
    "Session cleared.");
  updateControls();
}

for (const kind of Object.keys(uploads)) {
  uploads[kind].input.addEventListener("change", () => handleUpload(kind));
}
for (const key of ["body_colour", "pallu_colour", "body_motif_colour"]) {
  for (const colour of sareeColours) {
    const option = document.createElement("option");
    option.value = colour;
    option.textContent = colour[0].toUpperCase() + colour.slice(1);
    referenceFields[key].append(option);
  }
}
for (const [name, field] of Object.entries(referenceFields)) {
  field.addEventListener("change", () => {
    if (active) return;
    if (name === "body_motif") referenceFields.body_motif_colour.value = "";
    ui.consent.checked = false;
    clearResult();
    updateControls();
  });
}
ui["studio-form"].addEventListener("submit", generate);
ui["sample-button"].addEventListener("click", loadDemoImages);
ui["clear-session"].addEventListener("click", () => resetSession());
ui.consent.addEventListener("change", updateControls);
// Clear the previews even when this page is put into the browser's back-forward cache.
window.addEventListener("pagehide", () => resetSession(false));
readStatus();
