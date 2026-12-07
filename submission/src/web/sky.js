// Starwish sky: MIT-licensed star engine (three.js bundled).
// Source: https://github.com/Win-Hao/starflow (see THIRD_PARTY_NOTICES.md).
// Loaded as an ES module so the main app.js stays a classic script.
import { createAstraScene, detectWebGL } from "./vendor/starflow.js";

const canvas = document.getElementById("sky");

if (canvas && detectWebGL()) {
  try {
    const narrow = window.matchMedia("(max-width: 900px)").matches;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const astra = createAstraScene(canvas, { autoRotate: true });
    astra.setSource(
      { type: "galaxy" },
      {
        starCount: narrow ? 1800 : 3000,
        backgroundRatio: 0.16,
        palette: "gold",
        size: narrow ? 1.7 : 1.85,
        scatter: 0.041,
        rotationDepth: 1.4,
        seed: 0
      }
    );
    astra.setConfig({
      bloomIntensity: 0.9,
      bloomThreshold: 0.085,
      intensity: 1.32,
      flowSpeed: 0.5,
      twinkleSpeed: 0.45,
      introDuration: reduce ? 0.01 : 3.2,
      ambientColor: "#222a44",
      ambientOpacity: 0.45,
      vignette: 0.9,
      center: [0, -0.06],
      fillX: 0.96,
      fillY: 1.0,
      quality: narrow ? "lite" : "full"
    });

    document.body.classList.add("sky-live");
    window.__starflow = astra;
  } catch (err) {
    // Keep the CSS starfield fallback when WebGL is unavailable or init fails.
    console.warn("[sky] disabled:", err);
  }
}

