/* ===== Starwish galaxy: baked photoreal-ish spiral + runtime rotation =====
   Builds the galaxy once into offscreen canvases (dense arms, dust lanes,
   pink nebulae, warm bulge, background field), then spins/composites it.
   Canvas 2D only; one rAF loop; pauses when hidden or inactive. */
(function () {
  "use strict";

  function gauss() {
    var u = 0, v = 0;
    while (u === 0) u = Math.random();
    while (v === 0) v = Math.random();
    return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
  }
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }

  function makeCanvas(w, h) {
    var c = document.createElement("canvas");
    c.width = w; c.height = h;
    return c;
  }

  /* ---------- background star field ---------- */
  function buildStarField(size) {
    var c = makeCanvas(size, size);
    var g = c.getContext("2d");
    for (var i = 0; i < 1400; i++) {
      var x = Math.random() * size, y = Math.random() * size;
      var r = Math.random() < 0.94 ? 0.6 : 1.3;
      var a = 0.25 + Math.random() * 0.6;
      g.fillStyle = "rgba(" + (220 + Math.floor(Math.random() * 35)) + "," +
        (225 + Math.floor(Math.random() * 30)) + ",255," + a.toFixed(2) + ")";
      g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill();
      if (Math.random() < 0.012) {
        g.strokeStyle = "rgba(220,235,255,.45)";
        g.lineWidth = 0.7;
        g.beginPath();
        g.moveTo(x - 5, y); g.lineTo(x + 5, y);
        g.moveTo(x, y - 5); g.lineTo(x, y + 5);
        g.stroke();
      }
    }
    return c;
  }

  /* ---------- galaxy texture ---------- */
  function buildGalaxy(size, palette) {
    var c = makeCanvas(size, size);
    var g = c.getContext("2d");
    var cx = size / 2, cy = size / 2, R = size * 0.44;
    var img = g.createImageData(size, size);
    var d = img.data;

    function add(x, y, r, gg, b, a) {
      var xi = x | 0, yi = y | 0;
      if (xi < 1 || yi < 1 || xi >= size - 1 || yi >= size - 1) return;
      var i = (yi * size + xi) * 4;
      d[i] = Math.min(255, d[i] + r * a);
      d[i + 1] = Math.min(255, d[i + 1] + gg * a);
      d[i + 2] = Math.min(255, d[i + 2] + b * a);
      d[i + 3] = Math.min(255, d[i + 3] + a * 255);
    }

    var disc = g.createRadialGradient(cx, cy, 0, cx, cy, R * 1.08);
    disc.addColorStop(0, "rgba(255,232,190,.55)");
    disc.addColorStop(0.16, "rgba(205,195,255,.30)");
    disc.addColorStop(0.55, "rgba(110,130,230,.18)");
    disc.addColorStop(1, "rgba(60,80,160,0)");
    g.fillStyle = disc;
    g.beginPath(); g.arc(cx, cy, R * 1.08, 0, Math.PI * 2); g.fill();

    var arms = 3;
    var armTight = 3.05;
    // spiral arms: two populations, young blue knots + older warm stars
    for (var i = 0; i < 260000; i++) {
      var t = Math.pow(Math.random(), 0.62);
      var rr = 0.045 + t * 0.98;
      var arm = i % arms;
      var th = arm * (Math.PI * 2 / arms) + Math.log(1 + rr * 4.4) * armTight + gauss() * 0.085;
      var rad = rr * R;
      var x = cx + Math.cos(th) * rad + gauss() * 2.6;
      var y = cy + Math.sin(th) * rad * 0.8 + gauss() * 2.6;
      var m = clamp(rr * 1.15, 0, 1);
      var r0 = 255 * (1 - m) + 132 * m;
      var g0 = 226 * (1 - m) + 176 * m;
      var b0 = 176 * (1 - m) + 255 * m;
      add(x, y, r0, g0, b0, 0.06 + Math.random() * 0.4);
    }
    // inter-arm field (dim smooth population)
    for (var j = 0; j < 120000; j++) {
      var ang = Math.random() * Math.PI * 2;
      var rj = Math.pow(Math.random(), 0.55) * R * 1.02;
      var xj = cx + Math.cos(ang) * rj;
      var yj = cy + Math.sin(ang) * rj * 0.8;
      add(xj, yj, 190, 205, 255, 0.03 + Math.random() * 0.09);
    }
    // inner disc: warm haze between the bulge and the arms
    for (var q = 0; q < 70000; q++) {
      var aq = Math.random() * Math.PI * 2;
      var rq = (0.08 + Math.pow(Math.random(), 1.4) * 0.42) * R;
      add(cx + Math.cos(aq) * rq, cy + Math.sin(aq) * rq * 0.8,
        255, 224, 190, 0.05 + Math.random() * 0.12);
    }
    // bulge: dense warm core stars
    for (var k = 0; k < 30000; k++) {
      var a2 = Math.random() * Math.PI * 2;
      var r2 = Math.pow(Math.random(), 2.1) * R * 0.2;
      add(cx + Math.cos(a2) * r2, cy + Math.sin(a2) * r2 * 0.9,
        255, 232 + Math.random() * 20, 190 + Math.random() * 40, 0.14 + Math.random() * 0.45);
    }
    g.putImageData(img, 0, 0);

    // ---- dust lanes: dark filaments hugging the arms ----
    g.globalCompositeOperation = "source-over";
    for (var a = 0; a < arms; a++) {
      for (var s = 0; s < 46; s++) {
        var t2 = 0.16 + Math.random() * 0.8;
        var rad2 = t2 * R;
        var th2 = a * (Math.PI * 2 / arms) + Math.log(1 + t2 * 4.4) * armTight + (Math.random() - 0.5) * 0.16;
        g.save();
        g.translate(cx + Math.cos(th2) * rad2, cy + Math.sin(th2) * rad2 * 0.8);
        g.rotate(th2 + Math.PI / 2);
        g.strokeStyle = "rgba(26,14,20," + (0.10 + Math.random() * 0.16).toFixed(3) + ")";
        g.lineWidth = 2 + Math.random() * 9;
        g.beginPath();
        g.arc(0, 0, 18 + Math.random() * 60, -0.5, 0.5);
        g.stroke();
        g.restore();
      }
    }

    // ---- emission nebulae: pink / magenta knots along arms ----
    g.globalCompositeOperation = "lighter";
    for (var n = 0; n < 900; n++) {
      var tn = 0.14 + Math.pow(Math.random(), 0.7) * 0.84;
      var radn = tn * R;
      var armN = n % arms;
      var thn = armN * (Math.PI * 2 / arms) + Math.log(1 + tn * 4.4) * armTight + gauss() * 0.12;
      var xn = cx + Math.cos(thn) * radn;
      var yn = cy + Math.sin(thn) * radn * 0.8;
      var sz = 3 + Math.random() * 15;
      var gr = g.createRadialGradient(xn, yn, 0, xn, yn, sz);
      var hue = Math.random() < 0.62 ? "255,120,180" : "180,130,255";
      gr.addColorStop(0, "rgba(" + hue + ",.28)");
      gr.addColorStop(0.45, "rgba(" + hue + ",.14)");
      gr.addColorStop(1, "rgba(" + hue + ",0)");
      g.fillStyle = gr;
      g.beginPath(); g.arc(xn, yn, sz, 0, Math.PI * 2); g.fill();
    }

    // ---- bright stars with diffraction spikes ----
    for (var b2 = 0; b2 < 90; b2++) {
      var tb = 0.1 + Math.random() * 0.9;
      var rb = tb * R;
      var ab = Math.random() * Math.PI * 2;
      var xb = cx + Math.cos(ab) * rb, yb = cy + Math.sin(ab) * rb * 0.8;
      var bg = g.createRadialGradient(xb, yb, 0, xb, yb, 7);
      bg.addColorStop(0, "rgba(255,255,255,.95)");
      bg.addColorStop(0.3, "rgba(210,230,255,.35)");
      bg.addColorStop(1, "rgba(210,230,255,0)");
      g.fillStyle = bg;
      g.beginPath(); g.arc(xb, yb, 7, 0, Math.PI * 2); g.fill();
      g.strokeStyle = "rgba(220,235,255,.30)";
      g.lineWidth = 0.8;
      g.beginPath();
      g.moveTo(xb - 9, yb); g.lineTo(xb + 9, yb);
      g.moveTo(xb, yb - 9); g.lineTo(xb, yb + 9);
      g.stroke();
    }

    // ---- core glow + global tint ----
    var core = g.createRadialGradient(cx, cy, 0, cx, cy, R * 0.62);
    core.addColorStop(0, "rgba(255,252,240,1)");
    core.addColorStop(0.12, "rgba(255,244,214,.92)");
    core.addColorStop(0.32, "rgba(255,220,160,.42)");
    core.addColorStop(0.72, "rgba(255,200,130,.12)");
    core.addColorStop(1, "rgba(255,190,120,0)");
    g.fillStyle = core;
    g.beginPath(); g.arc(cx, cy, R * 0.62, 0, Math.PI * 2); g.fill();

    var halo = g.createRadialGradient(cx, cy, R * 0.2, cx, cy, R * 1.15);
    halo.addColorStop(0, "rgba(80,90,160,.10)");
    halo.addColorStop(0.7, "rgba(50,60,120,.05)");
    halo.addColorStop(1, "rgba(30,40,80,0)");
    g.fillStyle = halo;
    g.beginPath(); g.arc(cx, cy, R * 1.15, 0, Math.PI * 2); g.fill();

    // soften the 1px grain
    var soft = makeCanvas(size, size);
    var sg = soft.getContext("2d");
    if ("filter" in sg) sg.filter = "blur(0.5px)";
    sg.drawImage(c, 0, 0);
    return soft;
  }

  function create(canvas, opts) {
    opts = opts || {};
    var ctx = canvas.getContext("2d", { alpha: false });
    var W = 1, H = 1, dpr = 1, R = 1;
    var TEX = 2048;
    var liveSprites = [];
    var galaxyTex = null, fieldTex = null, photoTex = null;
    var rot = 0, spin = 1, targetSpin = 1;
    var mode = "orbit";
    var t = 0, last = 0, raf = 0, running = false, active = true;
    var flash = 0, ring = 0, bangT = 0, alphaG = 1;
    var particles = [];
    var samples = [];
    var pointer = { x: 0, y: 0, active: false };
    var view = { flatten: 0.8, coreScale: 1, centerY: 0, sizeScale: 2.35 };
    var reduce = !!opts.reduceMotion;
    var fps = 60, acc = 0, n = 0, quality = 1;

    function buildSprites() {
      liveSprites = ["#ffd479", "#fff4d6", "#9fd8ff", "#ffb4c8"].map(function (c) {
        var cv = document.createElement("canvas");
        cv.width = cv.height = 24;
        var g = cv.getContext("2d");
        var gr = g.createRadialGradient(12, 12, 0, 12, 12, 12);
        gr.addColorStop(0, "#fff");
        gr.addColorStop(0.25, c);
        gr.addColorStop(0.6, c);
        gr.addColorStop(1, "rgba(0,0,0,0)");
        g.fillStyle = gr; g.fillRect(0, 0, 24, 24);
        return cv;
      });
    }

    var live = [];
    function seedLive() {
      live.length = 0;
      var n = window.innerWidth < 900 ? 700 : 1400;
      for (var i = 0; i < n; i++) {
        var t = Math.pow(Math.random(), 0.6);
        var rr = 0.05 + t * 0.95;
        var arm = i % 3;
        var th = arm * (Math.PI * 2 / 3) + Math.log(1 + rr * 4.4) * 3.05 + gauss() * 0.1;
        var halo = Math.random() < 0.12;
        live.push({
          rn: rr + (Math.random() - 0.5) * 0.015,
          a: halo ? Math.random() * Math.PI * 2 : th,
          w: (0.16 + 0.5 / (0.5 + rr * 3)) * (0.85 + Math.random() * 0.3),
          size: 0.5 + Math.random() * 1.1,
          ci: Math.random() < 0.7 ? 0 : 1 + Math.floor(Math.random() * 3),
          tw: Math.random() * Math.PI * 2,
          ecc: 0.01 + Math.random() * 0.05
        });
      }
    }

    function loadPhoto() {
      var img = new Image();
      img.onload = function () {
        try {
          var c = document.createElement("canvas");
          c.width = 1600; c.height = 1600;
          var g = c.getContext("2d");
          g.drawImage(img, 0, 0, 1600, 1600);
          photoTex = c;
        } catch (e) { /* keep procedural */ }
      };
      img.src = "/static/assets/galaxy-m51.webp";
    }

    function build() {
      loadPhoto();
      buildSprites();
      seedLive();
      galaxyTex = buildGalaxy(TEX, "gold");
      fieldTex = buildStarField(1024);
      // sample arm positions for the bang particles
      samples.length = 0;
      for (var i = 0; i < 2200; i++) {
        var t2 = Math.pow(Math.random(), 0.6);
        var rr = 0.06 + t2 * 0.94;
        var arm = i % 3;
        var th = arm * (Math.PI * 2 / 3) + Math.log(1 + rr * 4.4) * 2.15 + gauss() * 0.1;
        samples.push({
          cos: Math.cos(th), sin: Math.sin(th), r: rr,
          c: rr < 0.45 ? "255,225,170" : "170,195,255"
        });
      }
    }

    function resize() {
      var r = canvas.getBoundingClientRect();
      if (r.width < 2 || r.height < 2) return;
      dpr = Math.min(2, window.devicePixelRatio || 1);
      W = Math.max(1, Math.round(r.width));
      H = Math.max(1, Math.round(r.height));
      var bw = Math.round(W * dpr), bh = Math.round(H * dpr);
      if (canvas.width !== bw || canvas.height !== bh) { canvas.width = bw; canvas.height = bh; }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      R = Math.min(W, H) * 0.5;
      ctx.fillStyle = "#04060f";
      ctx.fillRect(0, 0, W, H);
    }

    function drawField() {
      var s = Math.max(W, H) * 1.1;
      ctx.globalAlpha = 0.55;
      ctx.drawImage(fieldTex, W / 2 - s / 2, H / 2 - s / 2, s, s);
      ctx.globalAlpha = 1;
    }

    function drawGalaxy() {
      var size = R * (photoTex ? 2.75 : (view.sizeScale || 2.35));
      var cy = H * (0.5 + view.centerY);
      var px = pointer.active && !reduce ? (pointer.x - W / 2) * 0.02 : 0;
      var py = pointer.active && !reduce ? (pointer.y - H / 2) * 0.016 : 0;
      ctx.save();
      ctx.translate(W / 2 + px, cy + py);
      ctx.rotate(rot * (photoTex ? 0.3 : 0.55));
      if (photoTex) {
        ctx.scale(1, 0.88);
        ctx.globalAlpha = alphaG * 0.92;
        ctx.drawImage(photoTex, -size / 2, -size / 2, size, size);
      } else {
        ctx.scale(1, view.flatten / 0.8);
        ctx.globalAlpha = alphaG;
        ctx.drawImage(galaxyTex, -size / 2, -size / 2, size, size);
      }
      ctx.restore();
      ctx.globalAlpha = 1;
    }

    function drawLive(dt) {
      var S = R * (view.sizeScale || 2.35);
      var Rdisc = S * 0.44;
      var cy = H * (0.5 + view.centerY);
      var px = pointer.active && !reduce ? (pointer.x - W / 2) * 0.02 : 0;
      var py = pointer.active && !reduce ? (pointer.y - H / 2) * 0.016 : 0;
      ctx.globalCompositeOperation = "lighter";
      for (var i = 0; i < live.length; i++) {
        var st = live[i];
        var rr = st.rn * Rdisc * (1 + st.ecc * Math.cos(st.a * 2));
        var ang = st.a + rot;
        var x = W / 2 + Math.cos(ang) * rr + px;
        var y = cy + Math.sin(ang) * rr * view.flatten + py;
        if (pointer.active && !reduce) {
          var dx = x - pointer.x, dy = y - pointer.y;
          var d = Math.sqrt(dx * dx + dy * dy);
          if (d < 110 && d > 1) { var push = (1 - d / 110) * 16; x += dx / d * push; y += dy / d * push; }
        }
        var tw = 0.55 + 0.45 * Math.sin(t * 2.4 + st.tw);
        var size = st.size * (0.9 + 0.25 * tw) * 1.6;
        ctx.globalAlpha = Math.min(1, tw * 0.45) * (mode === "bang" ? Math.max(0, alphaG) : 1);
        ctx.drawImage(liveSprites[st.ci], x - size / 2, y - size / 2, size, size);
        st.a += st.w * spin * (reduce ? 0.3 : 1) * dt;
      }
      ctx.globalAlpha = 1;
    }

    function frame(now) {
      if (!active) return;
      var raw = last ? (now - last) / 1000 : 0.016;
      if (!last) last = now;
      var dt = Math.min(0.05, raw);
      last = now;
      t += dt;
      acc += raw; n++;
      if (n >= 45) {
        fps = n / acc; acc = 0; n = 0;
        if (fps < 40 && quality > 0.5) { quality = 0.6; }
      }

      spin += (targetSpin - spin) * Math.min(1, dt * 3.2);
      rot += spin * (reduce ? 0.012 : 0.05) * dt;

      if (mode === "bang") {
        bangT += dt;
        alphaG = Math.max(0, 1 - bangT * 1.1);
        for (var i = particles.length - 1; i >= 0; i--) {
          var p = particles[i];
          p.x += p.vx * dt; p.y += p.vy * dt;
          p.vx *= 0.992; p.vy *= 0.992;
          p.life -= dt;
          if (p.life <= 0) particles.splice(i, 1);
        }
      } else if (alphaG < 1) {
        alphaG = Math.min(1, alphaG + dt * 0.9);
      }

      ctx.globalCompositeOperation = "source-over";
      ctx.fillStyle = "#04060f";
      ctx.fillRect(0, 0, W, H);
      drawField();
      ctx.globalCompositeOperation = "lighter";
      drawGalaxy();
      drawLive(dt);

      if (mode === "bang") {
        for (var k = 0; k < particles.length; k++) {
          var q = particles[k];
          var a = Math.max(0, q.life / q.ttl);
          ctx.globalAlpha = a * 0.85;
          ctx.strokeStyle = "rgba(" + q.c + ",1)";
          ctx.lineWidth = 1.1;
          ctx.beginPath();
          ctx.moveTo(q.x, q.y);
          ctx.lineTo(q.x - q.vx * 0.035, q.y - q.vy * 0.035);
          ctx.stroke();
          ctx.globalAlpha = a;
          ctx.fillStyle = "rgba(" + q.c + ",1)";
          ctx.fillRect(q.x - 0.8, q.y - 0.8, 1.6, 1.6);
        }
        ctx.globalAlpha = 1;
      }

      if (ring > 0.001) {
        ring += dt * 1.4;
        ctx.globalAlpha = Math.max(0, 1 - ring / 1.7) * 0.7;
        ctx.strokeStyle = "rgba(255,232,180,.9)";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(W / 2, H * (0.5 + view.centerY), ring * R * 2.6, 0, Math.PI * 2);
        ctx.stroke();
      }
      if (flash > 0.001) {
        flash *= Math.pow(0.17, dt);
        var fg = ctx.createRadialGradient(W / 2, H / 2, 0, W / 2, H / 2, R * 1.9);
        fg.addColorStop(0, "rgba(255,252,242," + (0.95 * flash) + ")");
        fg.addColorStop(0.38, "rgba(255,222,160," + (0.5 * flash) + ")");
        fg.addColorStop(1, "rgba(255,200,120,0)");
        ctx.fillStyle = fg;
        ctx.fillRect(0, 0, W, H);
      }

      ctx.globalAlpha = 1;
      ctx.globalCompositeOperation = "source-over";
      raf = requestAnimationFrame(frame);
    }

    function start() { if (running) return; running = true; last = 0; raf = requestAnimationFrame(frame); }
    function stop() { running = false; if (raf) cancelAnimationFrame(raf); raf = 0; }

    build();
    resize();
    start();

    document.addEventListener("visibilitychange", function () {
      if (document.hidden) stop();
      else if (active) start();
    });

    return {
      resize: resize,
      setPointer: function (x, y, on) { pointer.x = x; pointer.y = y; pointer.active = !!on; },
      setPalette: function () {},
      setStarCount: function () {},
      setView: function (v) {
        if (!v) return;
        if (typeof v.flatten === "number") view.flatten = v.flatten;
        if (typeof v.coreScale === "number") view.coreScale = v.coreScale;
        if (typeof v.centerY === "number") view.centerY = v.centerY;
        if (typeof v.sizeScale === "number") view.sizeScale = v.sizeScale;
      },
      setActive: function (v) {
        active = !!v;
        if (active) { if (mode === "bang") { mode = "orbit"; alphaG = 1; particles.length = 0; } resize(); start(); }
        else stop();
      },
      nudge: function (da) { rot += da; },
      spinUp: function () { if (mode !== "bang") targetSpin = 9; },
      idle: function () { if (mode !== "bang") targetSpin = 1; },
      bang: function () {
        if (mode === "bang") return;
        mode = "bang";
        targetSpin = 0.3;
        flash = 1;
        ring = 0.01;
        bangT = 0;
        alphaG = 1;
        particles.length = 0;
        var cx = W / 2, cy = H * (0.5 + view.centerY);
        var size = R * (photoTex ? 2.75 : (view.sizeScale || 2.35));
        for (var i = 0; i < samples.length; i++) {
          var s = samples[i];
          var x = cx + s.cos * s.r * size;
          var y = cy + s.sin * s.r * size * view.flatten;
          var dx = x - cx, dy = y - cy;
          var d = Math.max(1, Math.sqrt(dx * dx + dy * dy));
          var sp = 160 + Math.random() * 520;
          particles.push({
            x: x, y: y,
            vx: (dx / d) * sp + (Math.random() - 0.5) * 60,
            vy: (dy / d) * sp + (Math.random() - 0.5) * 60,
            life: 0.9 + Math.random() * 1.1,
            ttl: 2,
            c: s.c
          });
        }
      },
      reform: function () {
        mode = "orbit";
        targetSpin = 1;
        flash = 0; ring = 0;
        particles.length = 0;
        alphaG = 0;
      },
      stats: function () {
        return { stars: "tex", spin: spin, mode: mode, w: W, h: H, fps: Math.round(fps), quality: quality, active: active };
      }
    };
  }

  window.__createGalaxy = create;
})();
