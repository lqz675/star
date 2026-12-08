// Starwish galaxy adapter: one canvas that lives on the opening screen,
// then moves into the wish pool frame.
const canvas = document.getElementById("sky");
const frame = document.getElementById("frame");
const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

let galaxy = null;

if (canvas && window.__createGalaxy) {
  try {
    var small = window.innerWidth < 900;
    galaxy = window.__createGalaxy(canvas, {
      starCount: small ? 1700 : 3000,
      reduceMotion: reduce
    });
    galaxy.setView({ flatten: 0.82, coreScale: 0.92, centerY: 0.14 });
    window.__galaxy = galaxy;
  } catch (err) {
    console.warn("[galaxy] disabled:", err);
    document.body.classList.add("no-sky");
  }
} else {
  document.body.classList.add("no-sky");
}

if (galaxy && canvas) {
  canvas.addEventListener("pointermove", function (e) {
    const r = canvas.getBoundingClientRect();
    galaxy.setPointer(e.clientX - r.left, e.clientY - r.top, true);
  }, { passive: true });
  canvas.addEventListener("pointerleave", function () { galaxy.setPointer(0, 0, false); });

  // drag rotates the whole disc
  let dragX = null;
  canvas.addEventListener("pointerdown", function (e) {
    dragX = e.clientX;
    canvas.setPointerCapture && canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener("pointermove", function (e) {
    if (dragX == null) return;
    const dx = e.clientX - dragX;
    dragX = e.clientX;
    galaxy.nudge(dx * 0.0045);
  });
  canvas.addEventListener("pointerup", function () { dragX = null; });
  canvas.addEventListener("pointercancel", function () { dragX = null; });
  if (window.ResizeObserver) new ResizeObserver(function () { galaxy.resize(); }).observe(canvas);
}

// Called by the opening screen: move the same canvas into the pool frame.
window.__starwishEnter = function () {
  if (!galaxy || !frame || !canvas) return;
  if (canvas.parentElement !== frame) frame.insertBefore(canvas, frame.firstChild);
  galaxy.setView({ flatten: 0.56, coreScale: 0.64, centerY: 0, starCount: window.innerWidth < 900 ? 1000 : 2200 });
  galaxy.resize();
  galaxy.idle();
};

window.__starwishPalette = function (palette) {
  if (galaxy) galaxy.setPalette(palette);
};

// Keep the intro orbit slowly spinning even without pointer input.
window.addEventListener("resize", function () { if (galaxy) galaxy.resize(); });
