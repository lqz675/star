// Starwish sky: MIT-licensed star engine (three.js bundled).
// Source: https://github.com/Win-Hao/starflow (see THIRD_PARTY_NOTICES.md).
// The canvas starts inside the opening screen, then moves into the pool frame.
import { createAstraScene, detectWebGL } from "./vendor/starflow.js";

const canvas = document.getElementById("sky");
const frame = document.getElementById("frame");
const intro = document.getElementById("intro");
const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const narrow = () => window.innerWidth < 900;

let astra = null;

const INTRO = {
  starCount: 3800,
  backgroundRatio: 0.16,
  palette: "gold",
  size: 1.95,
  scatter: 0.041,
  rotationDepth: 1.4,
  seed: 0
};

const GAME = () => ({
  starCount: narrow() ? 1800 : 2800,
  backgroundRatio: 0.16,
  palette: "gold",
  size: narrow() ? 1.7 : 1.82,
  scatter: 0.041,
  rotationDepth: 1.4,
  seed: 0
});

function config(mode) {
  if (mode === "intro") {
    return {
      bloomIntensity: 0.92,
      bloomThreshold: 0.085,
      intensity: 1.34,
      flowSpeed: 0.55,
      twinkleSpeed: 0.45,
      introDuration: reduce ? 0.01 : 3.4,
      ambientColor: "#222a44",
      ambientOpacity: 0.45,
      vignette: 0.9,
      center: [0, 0],
      fillX: 0.92,
      fillY: 0.98,
      quality: narrow() ? "lite" : "full"
    };
  }
  return {
    bloomIntensity: 0.9,
    bloomThreshold: 0.085,
    intensity: 1.32,
    flowSpeed: 0.5,
    twinkleSpeed: 0.45,
    introDuration: reduce ? 0.01 : 1.5,
    ambientColor: "#222a44",
    ambientOpacity: 0.45,
    vignette: 0.9,
    center: [0, -0.06],
    fillX: 0.96,
    fillY: 1.0,
    quality: narrow() ? "lite" : "full"
  };
}

function apply(mode) {
  if (!astra) return;
  astra.setSource({ type: "galaxy" }, mode === "intro" ? INTRO : GAME());
  astra.setConfig(config(mode));
}

if (canvas && detectWebGL()) {
  try {
    astra = createAstraScene(canvas, { autoRotate: true });
    apply("intro");
    window.__starflow = astra;
  } catch (err) {
    console.warn("[sky] disabled:", err);
    document.body.classList.add("no-sky");
  }
} else {
  document.body.classList.add("no-sky");
}

// Called by the opening screen: move the same canvas into the pool frame.
window.__starwishEnter = function () {
  if (!astra || !frame || !canvas) return;
  if (canvas.parentElement !== frame) frame.insertBefore(canvas, frame.firstChild);
  apply("game");
};

// Keep the palette in sync with the operator's starlight choice.
window.__starwishPalette = function (palette) {
  if (!astra) return;
  const base = canvas.parentElement === frame ? GAME() : INTRO;
  astra.setSource({ type: "galaxy" }, Object.assign({}, base, { palette: palette }));
  astra.setConfig({ introDuration: 1.2 });
};
