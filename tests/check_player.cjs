// Run against a served docs/ directory with Playwright and Chromium installed.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const { chromium } = require("playwright");

const root = path.resolve(__dirname, "..");
const base = process.argv[2] || "http://127.0.0.1:8765/";
const asset = path.join(root, "docs/demo/bobbin.webp");
const screenshots = process.env.PREVIEW_DIR;

function fixture() {
  const script = [
    "import io, json, sys, zipfile",
    "out = io.BytesIO()",
    "with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:",
    "    z.writestr('kit/pet.json', json.dumps(dict(id='local-kit', displayName='Local Kit', spriteVersionNumber=2, spritesheetPath='art/sheet.webp')))",
    "    z.write(sys.argv[1], 'kit/art/sheet.webp')",
    "sys.stdout.buffer.write(out.getvalue())",
  ].join("\n");
  const buffer = execFileSync(process.env.PYTHON || "python3", ["-c", script, asset]);
  return { name: "local-kit.zip", mimeType: "application/zip", buffer };
}

async function matches(page, selector, text) {
  await page.waitForFunction(([s, t]) => document.querySelector(s).textContent.includes(t), [selector, text]);
}

async function checkGallery(page, requests) {
  const cards = page.locator("#gallery figure");
  assert(await cards.count() > 1);
  assert(!requests.some(request => request.url().endsWith("-motion.webp")));
  for (const card of await cards.all()) {
    const play = card.getByRole("button", { name: /^Play / });
    await play.click();
    await card.locator("img").evaluate(img => img.decode());
    assert(await card.locator("img").evaluate(img => img.currentSrc.endsWith("-motion.webp") && img.naturalWidth === 192));
    assert(await card.getByRole("button", { name: /^Stop / }).isVisible());
    assert.equal(await page.locator("#gallery .playing").count(), 1);
  }
  const last = cards.last();
  await last.getByRole("button").press("Space");
  assert(await last.getByRole("button", { name: /^Play / }).isVisible());
  assert(!(await last.locator("img").getAttribute("src")).endsWith("-motion.webp"));
  await last.getByRole("button").press("Enter");
  await page.locator("header").scrollIntoViewIfNeeded();
  await page.waitForFunction(() => !document.querySelector("#gallery .playing"));
}

async function main() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_BIN || undefined });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 960 }, reducedMotion: "reduce" });
    const errors = [], requests = [];
    page.on("pageerror", error => errors.push(error.message));
    page.on("request", request => requests.push(request));
    await page.goto(base);
    await page.waitForSelector("#action:enabled");
    assert.equal(await page.locator("#play").innerText(), "Play");
    assert.equal(await page.locator("#action option").count(), 10);
    assert(!requests.some(r => /fflate|local-pet/.test(r.url())));
    if (screenshots) await page.screenshot({ path: path.join(screenshots, "desktop.png"), fullPage: true });
    for (const state of await page.locator("#action option").evaluateAll(opts => opts.map(o => o.value))) {
      await page.selectOption("#action", state);
      assert.equal(new URL(page.url()).searchParams.get("action"), state === "idle" ? null : state);
      assert(await page.locator("#sprite").evaluate(c => c.getContext("2d").getImageData(0, 0, 192, 208).data.some((v, i) => i % 4 === 3 && v > 0)));
    }
    await page.locator("#direction").focus();
    await page.keyboard.press("Home");
    for (let i = 0; i < 16; i++) {
      await matches(page, "#readout", i * 22.5 + "°");
      await page.keyboard.press("ArrowRight");
    }
    const field = await page.locator("#sprite").boundingBox();
    const cx = field.x + field.width / 2, cy = field.y + field.height / 2;
    await page.mouse.move(cx, cy);
    await matches(page, "#readout", "Center");
    for (const dy of [-2, 2, -2, 3]) {
      await page.mouse.move(cx, cy + dy);
      await matches(page, "#readout", "Center");
    }
    await page.mouse.move(cx, cy - 57);
    for (const dx of [10, 12, 11, 13]) {
      await page.mouse.move(cx + dx, cy - 57);
      assert.equal(await page.locator("#readout").innerText(), "Gaze · 0°");
    }
    await page.mouse.move(field.x + field.width + 10, cy);
    await matches(page, "#readout", "90°");
    await page.mouse.down();
    await page.mouse.move(field.x - 10, cy);
    await matches(page, "#readout", "270°");
    await page.mouse.up();
    await page.selectOption("#action", "waving");
    await page.click("#play");
    await page.waitForFunction(() => !document.querySelector("#readout").textContent.endsWith("1/4"));
    await page.click("#play");
    const frozen = await page.locator("#readout").innerText();
    await page.waitForTimeout(330);
    assert.equal(await page.locator("#readout").innerText(), frozen);
    await page.locator("#file").setInputFiles(asset);
    await matches(page, "#notice", "Opened bobbin.webp");
    const extraIdle = await page.evaluate(async () => {
      const { readLocal } = await import("./local-pet.mjs");
      const { cell, rows } = await (await fetch("demo/layout.json")).json();
      const image = await createImageBitmap(await (await fetch("demo/bobbin.webp")).blob());
      const sheet = new OffscreenCanvas(image.width, image.height);
      const ctx = sheet.getContext("2d");
      ctx.drawImage(image, 0, 0);
      const [w, h] = cell;
      ctx.drawImage(image, 0, 0, w, h, 6 * w, 0, w, h);
      image.close();
      const file = new File([await sheet.convertToBlob()], "extra-idle.png");
      return (await readLocal(file, cell, rows)).neutralColumn;
    });
    assert.equal(extraIdle, 6);
    await page.locator("#file").setInputFiles(fixture());
    await matches(page, "#pet-name", "Local Kit");
    await page.locator("#file").setInputFiles({ name: "small.png", mimeType: "image/png", buffer: Buffer.from("not an atlas") });
    await matches(page, "#notice", "1536 × 2288");
    assert.equal(await page.locator("#pet-name").innerText(), "Local Kit");
    if (process.argv[3]) {
      const archive = process.argv[3];
      const manifestName = execFileSync(process.env.PYTHON || "python3", ["-c", [
        "import json, sys, zipfile",
        "with zipfile.ZipFile(sys.argv[1]) as pet:",
        "    manifest, = (key for key in pet.namelist() if key.split('/')[-1] == 'pet.json')",
        "    print(json.loads(pet.read(manifest))['displayName'])",
      ].join("\n"), archive], { encoding: "utf8" }).trim();
      await page.locator("#file").setInputFiles(archive);
      await matches(page, "#notice", "Opened " + path.basename(archive));
      assert.equal(await page.locator("#pet-name").innerText(), manifestName);
    }
    await page.click("#reset");
    await matches(page, "#pet-name", "Bobbin");
    assert(await page.locator("#reset").isHidden());
    assert(!requests.some(r => r.method() !== "GET" && /^https?:/.test(r.url())));
    await checkGallery(page, requests);
    await page.context().grantPermissions(["clipboard-read", "clipboard-write"], { origin: new URL(base).origin });
    for (const [label, selector] of [["Copy command", "#install-command"], ["Copy prompt", "#commands"]]) {
      await page.getByRole("button", { name: label, exact: true }).click();
      await matches(page, `button[data-copy="${selector.slice(1)}"]`, "Copied");
      assert.equal(await page.evaluate(() => navigator.clipboard.readText()), await page.locator(selector).textContent());
    }

    const phone = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    phone.on("pageerror", error => errors.push(error.message));
    await phone.goto(new URL("?action=gaze", base).href);
    await phone.waitForSelector("#gaze-tools:visible");
    const pet = await phone.locator("#sprite").boundingBox();
    await phone.touchscreen.tap(pet.x - 6, pet.y + pet.height / 2);
    await matches(phone, "#readout", "270°");
    assert(await phone.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    if (screenshots) await phone.screenshot({ path: path.join(screenshots, "mobile.png"), fullPage: true });
    await phone.selectOption("#action", "idle");
    await phone.locator("footer").scrollIntoViewIfNeeded();
    // When the stage is fully out of view its animation timer should stop.
    await phone.setViewportSize({ width: 390, height: 360 });
    await phone.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    await phone.waitForFunction(() => document.querySelector("#stage").getBoundingClientRect().bottom < 0);
    await phone.waitForTimeout(220);
    const parked = await phone.locator("#readout").innerText();
    await phone.waitForTimeout(360);
    assert.equal(await phone.locator("#readout").innerText(), parked);
    const galleryPet = phone.locator("#pet-flamingo");
    await galleryPet.getByRole("button", { name: /^Play / }).tap();
    assert(await galleryPet.getByRole("button", { name: /^Stop / }).isVisible());
    await galleryPet.locator("img").evaluate(img => img.decode());
    await galleryPet.getByRole("button").tap();
    assert(await phone.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    assert.deepEqual(errors, []);
    console.log("Passed actions, gaze, local imports, gallery playback, keyboard, touch, reduced motion and offscreen pause.");
  } finally { await browser.close(); }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
