const gallery = document.querySelector("#gallery");
const status = gallery.querySelector("[role=status]");
let active = null;

function show(clip, playing) {
  const verb = playing ? "Stop" : "Play";
  clip.button.querySelector("span").textContent = verb;
  clip.button.setAttribute("aria-label", verb + " " + clip.label);
  clip.button.classList.toggle("playing", playing);
  clip.image.src = playing ? clip.motion : clip.poster;
}

function stop() {
  if (!active) return;
  visibility.unobserve(active.stage);
  show(active, false);
  active = null;
}

const visibility = new IntersectionObserver(entries => {
  if (entries.some(entry => entry.target === active?.stage && !entry.isIntersecting)) stop();
});

for (const card of gallery.querySelectorAll(".pet-card")) {
  const link = card.querySelector(".clip-control");
  const image = card.querySelector("img");
  // The HTML link plays the WebP directly when scripting is unavailable.
  const button = document.createElement("button");
  button.type = "button";
  button.className = link.className;
  button.setAttribute("aria-label", link.getAttribute("aria-label"));
  button.append(...link.childNodes);
  link.replaceWith(button);

  const label = card.querySelector("h3").textContent + " — " + card.querySelector("figcaption p").textContent;
  const clip = { button, image, label, stage: image.parentElement, motion: link.href, poster: image.src };
  button.addEventListener("click", () => {
    const replaying = active === clip;
    stop();
    status.textContent = "";
    if (replaying) return;
    active = clip;
    show(clip, true);
    visibility.observe(clip.stage);
  });
  image.addEventListener("error", () => {
    if (active !== clip) return;
    stop();
    status.textContent = "Could not load " + label + ". Select Play to try again.";
  });
}

document.addEventListener("visibilitychange", () => { if (document.hidden) stop(); });
matchMedia("(prefers-reduced-motion: reduce)").addEventListener("change", event => {
  if (event.matches) stop();
});
