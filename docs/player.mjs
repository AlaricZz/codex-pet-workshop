import { pointerDirection } from "./gaze.mjs";

const el = id => document.getElementById(id);
const action = el("action"), play = el("play"), file = el("file"), sprite = el("sprite");
const direction = el("direction"), gazeTools = el("gaze-tools"), notice = el("notice");
const field = el("field"), reset = el("reset");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
const ctx = sprite.getContext("2d");
const hint = "Open a v2 ZIP or sprite sheet. Your file stays in this browser.";
const gazeHint = "Point or tap inside the preview, or use the direction slider.";
let rows, cell, sample, current, frame = 0, gaze = null, timer = null;
let visible = true, playing = !reduced.matches, loadID = 0;

function say(message, error = false) {
  notice.textContent = message;
  notice.dataset.error = String(error);
}

function paint() {
  if (!current) return;
  const tracking = action.value === "gaze";
  const row = tracking ? (gaze === null ? "idle" : gaze < 8 ? "look-a" : "look-b") : action.value;
  const col = tracking ? (gaze === null ? current.neutralColumn : gaze % 8) : frame;
  const [w, h] = cell;
  ctx.clearRect(0, 0, w, h);
  ctx.drawImage(current.image, col * w, Object.keys(rows).indexOf(row) * h, w, h, 0, 0, w, h);
  const angle = gaze === null ? "Center" : gaze * 22.5 + "°";
  const name = action.selectedOptions[0].text;
  const label = tracking ? "Gaze · " + angle : name + " · " + (frame + 1) + "/" + rows[row];
  el("readout").textContent = label;
  sprite.setAttribute("aria-label", current.name + ", " + (tracking ? "looking " + angle : name));
  direction.value = gaze ?? 0;
  direction.setAttribute("aria-valuetext", gaze === null ? angle : angle + " clockwise from up");
  el("angle").value = angle;
}

function playback() {
  clearInterval(timer);
  timer = null;
  const tracking = action.value === "gaze";
  play.hidden = tracking;
  gazeTools.hidden = !tracking;
  play.textContent = playing ? "Pause" : "Play";
  play.setAttribute("aria-label", playing ? "Pause animation" : "Play animation");
  if (current && !tracking && playing && visible && !document.hidden) {
    timer = setInterval(() => {
      frame = (frame + 1) % rows[action.value];
      paint();
    }, 150);
  }
}

function switchAction(updateLink = true) {
  frame = 0;
  gaze = null;
  if (updateLink) {
    const url = new URL(location.href);
    if (action.value === "idle") url.searchParams.delete("action");
    else url.searchParams.set("action", action.value);
    history.replaceState(null, "", url);
  }
  say(action.value === "gaze" ? gazeHint : hint);
  playback();
  paint();
}

function choosePet(pet) {
  current = pet;
  el("pet-name").textContent = pet.name;
  reset.hidden = current === sample;
  switchAction(false);
}

action.addEventListener("change", () => switchAction());
play.addEventListener("click", () => { playing = !playing; playback(); });
direction.addEventListener("input", () => { gaze = Number(direction.value); paint(); });
direction.addEventListener("keydown", event => {
  if (event.key === "Home" && gaze === null) { gaze = 0; paint(); }
});
function lookAt(event) {
  if (action.value !== "gaze" || !current || !event.isPrimary) return;
  const box = sprite.getBoundingClientRect();
  const dx = event.clientX - (box.left + box.width / 2);
  const dy = event.clientY - (box.top + box.height / 2);
  const next = pointerDirection(dx, dy, gaze);
  if (gaze !== next) { gaze = next; paint(); }
}
field.addEventListener("pointermove", lookAt);
field.addEventListener("pointerdown", event => {
  if (action.value !== "gaze" || !event.isPrimary || event.button !== 0) return;
  field.setPointerCapture(event.pointerId);
  lookAt(event);
});
field.addEventListener("pointercancel", event => {
  if (event.isPrimary && action.value === "gaze") { gaze = null; paint(); }
});
document.addEventListener("visibilitychange", playback);
reduced.addEventListener("change", () => { playing = !reduced.matches; playback(); });
new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; playback(); })
  .observe(el("stage"));

file.addEventListener("change", async () => {
  const selected = file.files[0];
  file.value = "";
  if (!selected) return;
  const request = ++loadID;
  say("Checking " + selected.name + "…");
  try {
    const { readLocal } = await import("./local-pet.mjs");
    const pet = await readLocal(selected, cell, rows);
    if (request !== loadID) return;
    choosePet(pet);
    say("Opened " + selected.name + " on this device.");
  } catch (error) {
    if (request === loadID) say(error.message || "Could not read this pet file.", true);
  }
});
reset.addEventListener("click", () => { loadID++; choosePet(sample); });

if (navigator.clipboard?.writeText) {
  for (const button of document.querySelectorAll("[data-copy]")) {
    const label = button.textContent;
    let resetLabel;
    button.hidden = false;
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(el(button.dataset.copy).textContent);
        button.textContent = "Copied";
      } catch { button.textContent = "Select text to copy"; }
      clearTimeout(resetLabel);
      resetLabel = setTimeout(() => { button.textContent = label; }, 1800);
    });
  }
}

async function start() {
  const image = new Image();
  image.src = "demo/bobbin.webp";
  const [layout] = await Promise.all([
    fetch("demo/layout.json").then(r => {
      if (!r.ok) throw new Error("Could not load the desktop pet layout.");
      return r.json();
    }), image.decode(),
  ]);
  rows = layout.rows; cell = layout.cell;
  const requested = new URL(location.href).searchParams.get("action");
  if ([...action.options].some(o => o.value === requested)) action.value = requested;
  sample = { name: "Bobbin", image, neutralColumn: layout.neutralColumn ?? 0 };
  file.disabled = action.disabled = play.disabled = false;
  choosePet(sample);
}
start().catch(() => say("The preview could not load. Reload this page or download Bobbin above.", true));
