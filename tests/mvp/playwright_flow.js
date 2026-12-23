"use strict";

async function runMvpFlow(browserPage, { baseUrl, personPath, sareePath, referenceNotes = false }) {
  const local = new URL(baseUrl);
  if (local.protocol !== "http:" || local.hostname !== "127.0.0.1" ||
      local.username || local.password || local.pathname !== "/" || local.search || local.hash) {
    throw new Error("Use the offline fixture on an exact loopback origin.");
  }
  const page = await browserPage.context().newPage();
  let blocked = 0;
  const loopbackOnly = (route) => {
    if (new URL(route.request().url()).origin === local.origin) return route.continue();
    blocked += 1;
    return route.abort();
  };
  const check = (condition, message) => {
    if (!condition) throw new Error(message);
  };
  const locate = (id) => page.locator("#" + id);
  const responseTo = (path, method) => page.waitForResponse((response) =>
    response.url() === local.origin + path && response.request().method() === method,
  { timeout: 10000 });
  const upload = async () => {
    await locate("person").setInputFiles(personPath);
    await locate("saree").setInputFiles(sareePath);
    for (const id of ["person-preview", "saree-preview"]) {
      await locate(id).waitFor({ state: "visible", timeout: 5000 });
      await locate(id).evaluate((image) => image.decode());
    }
    check(await locate("consent-row").isVisible(), "The Genlook consent row is missing.");
    check(!await locate("consent").isChecked(), "New uploads must clear consent.");
    check(await locate("generate").isDisabled(), "Generation was enabled without consent.");
  };
  const clear = async () => {
    await locate("clear-session").click();
    for (const id of ["person-preview", "saree-preview", "result-image"]) {
      check(await locate(id).isHidden(), "Clear session left a visible image.");
      check(await locate(id).getAttribute("src") === null, "Clear session retained an image URL.");
    }
    check(await locate("download").getAttribute("href") === null, "Clear session retained a download URL.");
    check(!await locate("consent").isChecked(), "Clear session retained consent.");
    check(await locate("generate").isDisabled(), "Clear session left generation enabled.");
    if (referenceNotes) check(await locate("body-colour").inputValue() === "", "Clear session retained reference details.");
  };

  try {
    await page.route("**/*", loopbackOnly);
    const [health, document] = await Promise.all([
      responseTo("/api/status", "GET"),
      page.goto(local.href, { timeout: 10000 }),
    ]);
    check(document.status() === 200 && health.status() === 200, "The app or its status endpoint is unavailable.");
    const status = await health.json();
    check(status.mode === "genlook" && status.ready === true &&
          status.notice === "Offline browser test. Your uploads stay on this computer.",
    "Photo uploads require the offline Genlook test server.");

    await upload();
    const declined = await page.evaluate(async () => {
      const response = await fetch("/api/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode: "genlook", drape: "nivi", person: "YQ==", saree: "Yg==" }),
      });
      return { status: response.status, error: (await response.json()).error };
    });
    check(declined.status === 400 && declined.error.includes("Confirm permission"),
          "The backend did not enforce consent.");

    if (referenceNotes) {
      check(status.reference_notes === true, "The app did not advertise Genlook reference details.");
      await locate("reference-details").locator("summary").click();
      await locate("consent").check();
      await locate("body-colour").selectOption("maroon");
      await locate("body-motif").selectOption("geometric");
      await locate("body-motif-colour").selectOption("gold");
      check(!await locate("consent").isChecked() && await locate("generate").isDisabled(),
            "An edited reference description did not require consent again.");
    }
    await locate("consent").check();
    const [success] = await Promise.all([responseTo("/api/generate", "POST"), locate("generate").click()]);
    check(success.status() === 200, "Mocked generation did not return HTTP 200.");
    await locate("result-image").waitFor({ state: "visible", timeout: 5000 });
    await locate("result-image").evaluate((image) => image.decode());
    const [download] = await Promise.all([
      page.waitForEvent("download", { timeout: 5000 }), locate("download").click(),
    ]);
    try {
      check(download.suggestedFilename() === "saree-preview.png" && await download.failure() === null,
            "The preview download failed.");
    } finally {
      await download.delete();
    }
    await clear();

    await upload();
    await locate("consent").check();
    const [failure] = await Promise.all([responseTo("/api/generate", "POST"), locate("generate").click()]);
    check(failure.status() === 502, "The fixture did not return the expected Genlook failure.");
    const message = locate("result-status").filter({ hasText: "Genlook could not complete the try-on." });
    await message.waitFor({ state: "visible", timeout: 5000 });
    check(await message.getAttribute("data-error") === "true", "The provider failure was not marked as an error.");
    check(await locate("result-image").isHidden(), "An image was displayed after the provider failed.");
    await clear();
    check(blocked === 0, "The application attempted a request outside the fixture origin.");
    return {
      health: 200, decodedInputPreviews: 2, backendConsentRejection: 400,
      generation: 200, download: "passed", providerError: 502, clearChecks: 2, externalRequests: 0,
      conditionedWireRequest: referenceNotes,
    };
  } finally {
    await page.close();
  }
}

module.exports = { runMvpFlow };
