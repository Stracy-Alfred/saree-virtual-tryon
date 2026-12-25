"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const staticDir = path.resolve(__dirname, "../../mvp/static");
const source = fs.readFileSync(path.join(staticDir, "app.js"), "utf8");
const html = fs.readFileSync(path.join(staticDir, "index.html"), "utf8");
const ids = Array.from(html.matchAll(/\bid="([^"]+)"/g), (match) => match[1]);
const vertexStatus = {
  mode: "vertex", ready: true, message: "", provider_name: "Google Virtual Try-On",
  notice: "Both images go to Google. Google Virtual Try-On has no Nivi control, so the drape may differ."
};
const demoStatus = {
  mode: "demo", ready: true, message: "", provider_name: "Demo mode", notice: "Uploads stay on this computer."
};
const genlookStatus = {
  mode: "genlook", ready: true, message: "", provider_name: "Genlook", reference_notes: true,
  notice: "Both images go to Genlook for processing."
};
const fakeImage = new Blob(["fixture"], { type: "image/png" });

async function mount(status, {
  generateStatus = 200,
  generateBody = { demo: false, mime: "image/png", image: "eA==" },
  generateRequest,
  refreshedStatus = status,
  statusNetworkError = false,
  timers = { setTimeout, clearTimeout }
} = {}) {
  const calls = [];
  let nextUrl = 0;
  let nextStatus = status;
  const revoked = [];
  const blobs = [];
  const elements = Object.fromEntries(ids.map((id) => {
    const element = {
      handlers: {}, dataset: {}, files: [], options: [], hidden: false,
      setAttribute() {}, removeAttribute(name) { delete this[name]; },
      append(option) { this.options.push(option); },
      closest() { return { classList: { toggle() {} } }; },
      addEventListener(name, callback) { this.handlers[name] = callback; },
      reset() { elements.consent.checked = false; }
    };
    return [id, element];
  }));
  elements.drape.value = "nivi";
  vm.runInNewContext(source, {
    document: { getElementById: (id) => elements[id], createElement: () => ({}) },
    window: { addEventListener() {} },
    File, Blob, AbortController, atob, btoa, ...timers,
    URL: {
      createObjectURL: (blob) => {
        blobs.push(blob);
        return "blob:fixture-" + (++nextUrl);
      },
      revokeObjectURL: (url) => revoked.push(url)
    },
    fetch: async (url, options) => {
      calls.push([url, options]);
      if (url === "/api/status") {
        if (statusNetworkError) throw new TypeError("Failed to fetch");
        const currentStatus = nextStatus;
        nextStatus = refreshedStatus;
        return { ok: true, json: async () => currentStatus };
      }
      if (url === "/api/generate") {
        if (generateRequest) return generateRequest(options);
        return { ok: generateStatus === 200, status: generateStatus, json: async () => generateBody };
      }
      assert.match(url, /^\/demo-(person|saree)\.png$/);
      return { ok: true, blob: async () => fakeImage };
    }
  });
  await new Promise((resolve) => setImmediate(resolve));
  return { elements, calls, revoked, blobs };
}

function selectImages(elements) {
  for (const role of ["person", "saree"]) {
    elements[role].files = [fakeImage];
    elements[role].handlers.change();
  }
}

function submitted(calls) {
  return calls.filter(([url]) => url === "/api/generate");
}

const event = { preventDefault() {} };

test("a legacy health response calls for restarting the old server", async () => {
  const { elements, calls } = await mount({ mode: "demo", ready: true, message: "" });
  selectImages(elements);
  await elements["studio-form"].handlers.submit(event);
  assert.equal(elements["mode-badge"].textContent, "Restart needed");
  assert.match(elements["mode-note"].textContent, /old app server.*python -B -m mvp\.server/);
  assert.equal(elements.generate.disabled, true);
  assert.equal(submitted(calls).length, 0);
});

test("a refused status connection shows how to start the server", async () => {
  const { elements } = await mount(demoStatus, { statusNetworkError: true });
  assert.equal(elements["mode-badge"].textContent, "Offline");
  assert.match(elements["mode-note"].textContent, /python -B -m mvp\.server/);
  assert.equal(elements.generate.disabled, true);
});

test("server-selected Vertex consent gates a single preview request", async () => {
  const { elements, calls } = await mount(vertexStatus);
  assert.equal(elements["mode-badge"].textContent, "Google Virtual Try-On");
  assert.equal(elements["mode-note"].textContent, vertexStatus.notice);
  assert.match(elements["consent-text"].textContent, /send both images to Google Virtual Try-On/);
  assert.equal(elements["sample-button"].hidden, true);
  assert.equal(elements["consent-row"].hidden, false);
  selectImages(elements);
  await elements["studio-form"].handlers.submit(event);
  assert.equal(submitted(calls).length, 0);

  elements.consent.checked = true;
  elements.consent.handlers.change();
  await Promise.all([
    elements["studio-form"].handlers.submit(event),
    elements["studio-form"].handlers.submit(event)
  ]);
  assert.equal(submitted(calls).length, 1);
  const body = JSON.parse(submitted(calls)[0][1].body);
  assert.deepEqual(Object.keys(body).sort(), ["consent", "drape", "mode", "person", "saree"]);
  assert.equal(body.mode, "vertex");
  assert.equal(body.consent, true);
  assert.equal(elements["result-image"].hidden, false);
  assert.equal(elements.download.download, "saree-preview.png");
});

test("stale mode clears consent and refreshes server status without resubmitting", async () => {
  const message = "The processing mode changed. Refresh the page and try again.";
  const { elements, calls } = await mount(vertexStatus, {
    generateStatus: 409, generateBody: { error: message }, refreshedStatus: demoStatus
  });
  selectImages(elements);
  elements.consent.checked = true;
  elements.consent.handlers.change();
  await elements["studio-form"].handlers.submit(event);
  assert.deepEqual(calls.map(([url]) => url), ["/api/status", "/api/generate", "/api/status"]);
  assert.equal(elements["result-status"].textContent, message);
  assert.equal(elements.consent.checked, false);
  assert.equal(elements["consent-row"].hidden, true);
  assert.equal(elements["mode-badge"].textContent, "Demo mode");
  assert.equal(elements["result-image"].hidden, true);
});

test("provider setup state prevents sending either image", async () => {
  const message = "Configure Vertex on the server.";
  const { elements, calls } = await mount({ ...vertexStatus, ready: false, message });
  selectImages(elements);
  await elements["studio-form"].handlers.submit(event);
  assert.equal(elements["mode-badge"].textContent, "Setup needed");
  assert.equal(elements["mode-note"].textContent, message);
  assert.equal(elements["consent-row"].hidden, true);
  assert.equal(submitted(calls).length, 0);
});

test("hosted Demo requires upload consent and keeps the sample workflow", async () => {
  const { elements, calls } = await mount({ ...demoStatus, upload_consent: true }, {
    generateBody: { demo: true, mime: "image/png", image: "eA==" }
  });
  assert.equal(elements["sample-button"].hidden, false);
  assert.equal(elements["consent-row"].hidden, false);
  assert.match(elements["consent-text"].textContent, /both test images.*Render/);
  await elements["sample-button"].handlers.click();
  assert.equal(elements.generate.disabled, true);
  await elements["studio-form"].handlers.submit(event);
  assert.equal(submitted(calls).length, 0);
  elements.consent.checked = true;
  elements.consent.handlers.change();
  await elements["studio-form"].handlers.submit(event);
  assert.equal(submitted(calls).length, 1);
  const body = JSON.parse(submitted(calls)[0][1].body);
  assert.equal(body.mode, "demo");
  assert.equal(body.consent, true);
  assert.equal(elements.download.download, "saree-sample.png");
  selectImages(elements);
  assert.equal(elements.consent.checked, false);
  assert.equal(elements.generate.disabled, true);
});

test("hosted Genlook requires both-party consent and displays the provider result once", async () => {
  const { elements, calls, blobs } = await mount({ ...genlookStatus, upload_consent: true }, {
    generateBody: { demo: false, mime: "image/jpeg", image: "cHJvdmlkZXItaW1hZ2U=" }
  });
  selectImages(elements);
  assert.match(elements["consent-text"].textContent, /both images.*Render and Genlook/);
  await elements["studio-form"].handlers.submit(event);
  assert.equal(submitted(calls).length, 0);
  elements.consent.checked = true;
  elements.consent.handlers.change();
  await Promise.all([elements["studio-form"].handlers.submit(event), elements["studio-form"].handlers.submit(event)]);
  assert.equal(submitted(calls).length, 1);
  assert.equal(JSON.parse(submitted(calls)[0][1].body).consent, true);
  assert.equal(elements["result-badge"].textContent, "AI visualisation");
  assert.equal(elements.download.download, "saree-preview.jpg");
  assert.equal(await blobs.at(-1).text(), "provider-image");
  assert.equal(blobs.at(-1).type, "image/jpeg");
});

test("hosted Genlook errors and Demo-shaped responses never display a success", async () => {
  for (const [status, body, message] of [
    [402, { error: "Genlook reports insufficient credits." }, /insufficient credits/],
    [502, { error: "Genlook could not complete the try-on." }, /could not complete/],
    [504, { error: "Proxy timeout" }, /check the Genlook dashboard/i],
    [200, { demo: true, mime: "image/png", image: "eA==" }, /did not return a valid preview/]
  ]) {
    const { elements, calls } = await mount({ ...genlookStatus, upload_consent: true }, {
      generateStatus: status, generateBody: body
    });
    selectImages(elements);
    elements.consent.checked = true;
    elements.consent.handlers.change();
    await elements["studio-form"].handlers.submit(event);
    assert.equal(submitted(calls).length, 1);
    assert.equal(elements["result-image"].hidden, true);
    assert.equal(elements["result-status"].dataset.error, "true");
    assert.match(elements["result-status"].textContent, message);
  }
});

test("Genlook browser wait is bounded and a timeout never retries the POST", async () => {
  let expire;
  let cleared = false;
  const { elements, calls } = await mount({ ...genlookStatus, upload_consent: true }, {
    timers: {
      setTimeout(callback, milliseconds) {
        assert.equal(milliseconds, 120_000);
        expire = callback;
        return 1;
      },
      clearTimeout(id) { assert.equal(id, 1); cleared = true; }
    },
    generateRequest: ({ signal }) => new Promise((_, reject) => {
      signal.addEventListener("abort", () => reject(new Error("fixture aborted")), { once: true });
    })
  });
  selectImages(elements);
  elements.consent.checked = true;
  elements.consent.handlers.change();
  const generation = elements["studio-form"].handlers.submit(event);
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(submitted(calls).length, 1);
  expire();
  await generation;
  assert.equal(submitted(calls).length, 1);
  assert.equal(submitted(calls)[0][1].signal.aborted, true);
  assert.equal(cleared, true);
  assert.equal(elements["result-image"].hidden, true);
  assert.match(elements["result-status"].textContent, /check the Genlook dashboard/i);
});

test("demo samples, labelled download and local reset remain available", async () => {
  const { elements, calls, revoked } = await mount(demoStatus, {
    generateBody: { demo: true, mime: "image/png", image: "eA==" }
  });
  assert.equal(elements["sample-button"].hidden, false);
  assert.equal(elements["consent-row"].hidden, true);
  await elements["sample-button"].handlers.click();
  assert.equal(elements["person-preview"].hidden, false);
  assert.equal(elements["saree-preview"].hidden, false);
  await elements["studio-form"].handlers.submit(event);
  const body = JSON.parse(submitted(calls)[0][1].body);
  assert.equal(body.mode, "demo");
  assert.equal(Object.hasOwn(body, "consent"), false);
  assert.equal(Object.hasOwn(body, "reference_notes"), false);
  assert.equal(elements["reference-details"].hidden, true);
  assert.equal(elements.download.download, "saree-sample.png");
  assert.equal(elements["result-image"].hidden, false);
  elements["clear-session"].handlers.click();
  assert.equal(revoked.length, 3);
  assert.equal(elements["person-preview"].hidden, true);
  assert.equal(elements["saree-preview"].hidden, true);
  assert.equal(elements["result-image"].hidden, true);
  assert.equal(elements.download.href, undefined);
  assert.equal(elements.generate.disabled, true);
});

test("verified Genlook details go out only after consent and appear in the result guidance", async () => {
  const { elements, calls } = await mount(genlookStatus);
  assert.equal(elements["reference-details"].hidden, true);
  selectImages(elements);
  assert.equal(elements["reference-details"].hidden, false);
  assert.match(elements["consent-text"].textContent, /both images and any selected saree details to Genlook/);
  assert.deepEqual(elements["body-colour"].options.map(({ value }) => value),
    ["black", "white", "grey", "cream", "beige", "brown", "red", "maroon", "pink", "magenta",
      "orange", "yellow", "gold", "green", "teal", "blue", "indigo", "purple", "silver"]);
  assert.equal(elements["body-motif-colour"].disabled, true);
  elements.consent.checked = true;
  elements.consent.handlers.change();
  elements["body-colour"].value = "green";
  elements["body-colour"].handlers.change();
  elements["body-motif"].value = "tree";
  elements["body-motif"].handlers.change();
  assert.equal(elements["body-motif-colour"].disabled, false);
  elements["body-motif-colour"].value = "gold";
  elements["body-motif-colour"].handlers.change();
  elements["edge-a-border"].value = "absent";
  elements["edge-a-border"].handlers.change();
  assert.equal(elements.consent.checked, false);
  await elements["studio-form"].handlers.submit(event);
  assert.equal(submitted(calls).length, 0);

  elements.consent.checked = true;
  elements.consent.handlers.change();
  const generation = elements["studio-form"].handlers.submit(event);
  assert.equal(elements["body-colour"].disabled, true);
  assert.equal(elements["body-motif-colour"].disabled, true);
  await generation;
  assert.equal(elements["body-colour"].disabled, false);
  const body = JSON.parse(submitted(calls)[0][1].body);
  assert.deepEqual(body.reference_notes, {
    body_colour: "green", body_motif: "tree", body_motif_colour: "gold", edge_a_border: "absent"
  });
  assert.match(elements["result-status"].textContent, /details were sent.*Compare the person, saree colour/);
  assert.equal(elements.download.download, "saree-preview.png");
});

test("motif colour is cleared when no motif is verified and notes follow each saree photo", async () => {
  const { elements, calls } = await mount(genlookStatus);
  selectImages(elements);
  elements["pallu-colour"].value = "magenta";
  elements["body-motif"].value = "tree";
  elements["body-motif"].handlers.change();
  elements["body-motif-colour"].value = "gold";
  elements["body-motif"].value = "none";
  elements["body-motif"].handlers.change();
  assert.equal(elements["body-motif-colour"].value, "");
  assert.equal(elements["body-motif-colour"].disabled, true);

  elements.person.handlers.change();
  assert.equal(elements["pallu-colour"].value, "magenta");
  elements["reference-details"].open = true;
  elements.saree.handlers.change();
  assert.equal(elements["pallu-colour"].value, "");
  assert.equal(elements["body-motif"].value, "");
  assert.equal(elements["reference-details"].open, false);
  elements.consent.checked = true;
  elements.consent.handlers.change();
  await elements["studio-form"].handlers.submit(event);
  assert.equal(Object.hasOwn(JSON.parse(submitted(calls)[0][1].body), "reference_notes"), false);

  elements["pallu-colour"].value = "pink";
  elements["clear-session"].handlers.click();
  assert.equal(elements["pallu-colour"].value, "");
  assert.equal(elements["reference-details"].hidden, true);
  assert.equal(elements["result-image"].hidden, true);
});

test("a Genlook server without the capability still receives the original request shape", async () => {
  const { reference_notes: _ignored, ...legacyStatus } = genlookStatus;
  const { elements, calls } = await mount(legacyStatus);
  selectImages(elements);
  assert.equal(elements["reference-details"].hidden, true);
  elements.consent.checked = true;
  elements.consent.handlers.change();
  await elements["studio-form"].handlers.submit(event);
  const body = JSON.parse(submitted(calls)[0][1].body);
  assert.deepEqual(Object.keys(body).sort(), ["consent", "drape", "mode", "person", "saree"]);
  assert.equal(elements["result-image"].hidden, false);
});
