// Starwish sky wiring:
//  - opening screen: starflow's native 3D nebula (MIT, vendored)
//  - wish screen: our baked Canvas 2D galaxy
// The WebGL scene is disposed as soon as the player enters the wish screen.
import { createAstraScene, detectWebGL } from "./vendor/starflow.js";

const introCanvas = document.getElementById("skyIntro");
const wishCanvas = document.getElementById("sky");
const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const narrow = () => window.innerWidth < 900;

let astra = null;
let galaxy = null;
const useShader = /(?:^|[?&])galaxy=shader(?:&|$)/.test(location.search);
const glCanvas = document.getElementById("skyGL");

/* ---------- wish screen: optional shader galaxy ---------- */
if (useShader) {
  document.body.classList.add("shader-mode");
}

if (useShader && glCanvas && window.__createShaderGalaxy) {
  const sg = window.__createShaderGalaxy(glCanvas, { flatten: 0.62, scale: 0.8 });
  if (sg) {
    galaxy = {
      resize: sg.resize,
      setPointer: function (x, y) { sg.setPointer(x, y); },
      setPalette: function () {},
      setView: function () {},
      setStarCount: function () {},
      setActive: sg.setActive,
      nudge: function () {},
      spinUp: sg.spinUp,
      idle: sg.idle,
      bang: sg.bang,
      reform: sg.reform,
      stats: sg.stats
    };
    window.__galaxy = galaxy;
    galaxy.setActive(false);
  } else {
    document.body.classList.remove("shader-mode");
  }
}

/* ---------- wish screen: baked galaxy ---------- */
if (!galaxy && wishCanvas && window.__createGalaxy) {
  try {
    galaxy = window.__createGalaxy(wishCanvas, { starCount: 0, reduceMotion: reduce });
    galaxy.setView({ flatten: 0.66, centerY: 0.03, sizeScale: 3.1 });
    galaxy.setActive(false);
    window.__galaxy = galaxy;
  } catch (err) {
    console.warn("[galaxy] disabled:", err);
  }
}
if (galaxy) {
  wishCanvas.addEventListener("pointermove", function (e) {
    const r = wishCanvas.getBoundingClientRect();
    galaxy.setPointer(e.clientX - r.left, e.clientY - r.top, true);
  }, { passive: true });
  wishCanvas.addEventListener("pointerleave", function () { galaxy.setPointer(0, 0, false); });
  if (window.ResizeObserver) new ResizeObserver(function () { galaxy.resize(); }).observe(wishCanvas);
}

/* ---------- opening screen: starflow native nebula ---------- */
if (introCanvas && detectWebGL()) {
  try {
    astra = createAstraScene(introCanvas, { autoRotate: true });
    window.__astra = astra;
    astra.setSource({ type: "galaxy" }, {
      starCount: narrow() ? 2400 : 4200,
      size: narrow() ? 1.7 : 1.95,
      palette: "gold",
      scatter: 0.041,
      rotationDepth: 1.4,
      seed: 0,
      backgroundRatio: 0.16
    });
    astra.setConfig({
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
    });
  } catch (err) {
    console.warn("[starflow] disabled:", err);
    astra = null;
  }
}
if (!astra) document.body.classList.add("no-sky");

/* ---------- transition ---------- */
window.__starwishEnter = function () {
  if (astra) {
    try { astra.dispose(); } catch (e) {}
    astra = null;
    if (introCanvas && introCanvas.parentNode) introCanvas.parentNode.removeChild(introCanvas);
  }
  if (galaxy) {
    galaxy.setActive(true);
    galaxy.resize();
    galaxy.idle();
  }
};

window.__starwishPalette = function (palette) {
  if (galaxy) galaxy.setPalette(palette);
};

window.addEventListener("resize", function () {
  if (galaxy) galaxy.resize();
});
