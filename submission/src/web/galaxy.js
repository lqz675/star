/* ===== Starwish galaxy: orbiting stars, spin-up, big bang, reform =====
   Canvas 2D, no dependencies.
   Perf rules: one rAF loop, pause when hidden/inactive, cached gradients,
   reused arrays, reduced-motion path, adaptive star budget. */
(function () {
  "use strict";

  var PALETTES = {
    gold: ["#ffd479", "#fff3d4", "#9fd8ff", "#ffb4c8"],
    ice: ["#9fd8ff", "#eaf6ff", "#c9b6ff", "#ffd479"],
    ember: ["#ffb4c8", "#ffe3c4", "#ffd479", "#c9b6ff"]
  };

  function sprite(color, size) {
    var c = document.createElement("canvas");
    c.width = c.height = size;
    var g = c.getContext("2d");
    var r = size / 2;
    var grad = g.createRadialGradient(r, r, 0, r, r, r);
    grad.addColorStop(0, "#ffffff");
    grad.addColorStop(0.08, color);
    grad.addColorStop(0.3, color);
    grad.addColorStop(0.62, color);
    grad.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = grad;
    g.fillRect(0, 0, size, size);
    return c;
  }

  function create(canvas, opts) {
    opts = opts || {};
    var ctx = canvas.getContext("2d", { alpha: false });
    var W = 1, H = 1, dpr = 1, R = 1;
    var stars = [], dust = [], positions = [];
    var sprites = [], coreSprite = null, hazeSprite = null;
    var palette = "gold";
    var mode = "orbit";
    var spin = 1, targetSpin = 1;
    var t = 0, last = 0, raf = 0, running = false, active = true;
    var flash = 0, ring = 0, bangT = 0, reformT = 0;
    var pointer = { x: 0, y: 0, active: false };
    var starCount = opts.starCount || 1500, maxStars = starCount;
    var reduce = !!opts.reduceMotion;
    var nebGrad = null;
    var view = { flatten: 0.56, coreScale: 0.64, centerY: 0 };
    var fps = 60, frameAcc = 0, frameN = 0, quality = 1;

    function buildSprites() {
      var cols = PALETTES[palette] || PALETTES.gold;
      sprites = cols.map(function (c) { return sprite(c, 32); });
      var core = document.createElement("canvas");
      core.width = core.height = 256;
      var g = core.getContext("2d");
      var gr = g.createRadialGradient(128, 128, 0, 128, 128, 128);
      gr.addColorStop(0, "rgba(255,255,255,1)");
      gr.addColorStop(0.07, "rgba(255,244,214,.96)");
      gr.addColorStop(0.24, "rgba(255,212,121,.42)");
      gr.addColorStop(0.55, "rgba(255,170,90,.10)");
      gr.addColorStop(1, "rgba(255,150,80,0)");
      g.fillStyle = gr;
      g.fillRect(0, 0, 256, 256);
      coreSprite = core;
    }

    function buildHaze() {
      var c = document.createElement("canvas");
      c.width = c.height = 512;
      var g = c.getContext("2d");
      var gr = g.createRadialGradient(256, 256, 0, 256, 256, 256);
      gr.addColorStop(0, "rgba(255,228,170,.30)");
      gr.addColorStop(0.22, "rgba(255,200,130,.14)");
      gr.addColorStop(0.55, "rgba(150,170,255,.07)");
      gr.addColorStop(1, "rgba(80,90,160,0)");
      g.fillStyle = gr;
      g.fillRect(0, 0, 512, 512);
      g.globalCompositeOperation = "lighter";
      for (var i = 0; i < 2200; i++) {
        var ang = Math.random() * Math.PI * 2;
        var rad = Math.pow(Math.random(), 0.6) * 240;
        var x = 256 + Math.cos(ang) * rad;
        var y = 256 + Math.sin(ang) * rad * 0.58;
        var sz = Math.random() < 0.85 ? 0.8 : 1.6;
        g.fillStyle = "rgba(" + (200 + Math.floor(Math.random() * 55)) + "," +
          (190 + Math.floor(Math.random() * 60)) + "," + (170 + Math.floor(Math.random() * 80)) + "," +
          (0.05 + Math.random() * 0.16).toFixed(3) + ")";
        g.beginPath();
        g.arc(x, y, sz, 0, Math.PI * 2);
        g.fill();
      }
      hazeSprite = c;
    }

    function seed() {
      stars.length = 0;
      dust.length = 0;
      var arms = 3;
      for (var i = 0; i < starCount; i++) {
        var inner = Math.pow(Math.random(), 1.55);
        var rn = 0.04 + Math.pow(inner, 1.25) * 0.52;
        var arm = i % arms;
        var spiral = arm * (Math.PI * 2 / arms) + Math.log(rn * 10 + 1) * 2.1;
        var spread = 0.22 + rn * 0.95;
        var halo = Math.random() < 0.18;
        var a = halo ? Math.random() * Math.PI * 2 : spiral + (Math.random() - 0.5) * spread;
        stars.push({
          rn: halo ? 0.05 + Math.random() * 0.52 : rn,
          base: rn,
          a: a,
          w: (0.30 + 0.16 / (0.4 + rn * 2.4)) * (0.94 + Math.random() * 0.12),
          size: 1.5 + Math.random() * 3.2 + (halo ? 0 : 0.7),
          ci: Math.random() < 0.66 ? 0 : 1 + Math.floor(Math.random() * 3),
          ecc: 0.02 + Math.random() * 0.07,
          tw: Math.random() * Math.PI * 2,
          alive: 1,
          fly: 0.6 + Math.random() * 1.6
        });
      }
      for (var d = 0; d < 220; d++) {
        var dr = 0.07 + Math.pow(Math.random(), 0.75) * 0.46;
        dust.push({ rn: dr, a: Math.random() * Math.PI * 2, w: 0.16 + 0.7 / (0.4 + dr * 3.2), size: 0.7 + Math.random() });
      }
      positions = new Array(stars.length);
    }

    function buildNebula() {
      nebGrad = ctx.createRadialGradient(W / 2, H * 0.5, 0, W / 2, H * 0.5, R * 1.2);
      nebGrad.addColorStop(0, "rgba(58,48,112,.20)");
      nebGrad.addColorStop(0.5, "rgba(26,36,84,.09)");
      nebGrad.addColorStop(1, "rgba(4,6,15,0)");
    }

    function resize() {
      var r = canvas.getBoundingClientRect();
      if (r.width < 2 || r.height < 2) return; // hidden screen: keep the last valid buffer
      dpr = Math.min(2, window.devicePixelRatio || 1);
      W = Math.max(1, Math.round(r.width));
      H = Math.max(1, Math.round(r.height));
      var bw = Math.round(W * dpr), bh = Math.round(H * dpr);
      if (canvas.width !== bw || canvas.height !== bh) {
        canvas.width = bw;
        canvas.height = bh;
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      R = Math.min(W, H) * 0.5;
      ctx.fillStyle = "#04060f";
      ctx.fillRect(0, 0, W, H);
      buildNebula();
    }

    function posOf(s, dt) {
      var rr = (s.rn + Math.sin(t * 0.6 + s.tw * 3) * 0.004) * R * 2 * (1 + s.ecc * Math.cos(s.a * 2));
      var x = Math.cos(s.a) * rr;
      var y = Math.sin(s.a) * rr * view.flatten;
      var px = 0, py = 0;
      if (pointer.active && !reduce) {
        px = (pointer.x - W / 2) * 0.014;
        py = (pointer.y - H / 2) * 0.011;
        var ddx = x + W / 2 - pointer.x, ddy = y + H / 2 - pointer.y;
        var dd = Math.sqrt(ddx * ddx + ddy * ddy);
        if (dd < 130 && dd > 1) {
          var push = (1 - dd / 130) * 26;
          x += (ddx / dd) * push;
          y += (ddy / dd) * push;
        }
      }
      s.a += s.w * spin * (reduce ? 0.3 : 1) * dt;
      var back = s.a - s.w * spin * 0.045;
      var rr2 = s.rn * R * 2 * (1 + s.ecc * Math.cos(back * 2));
      var x2 = Math.cos(back) * rr2, y2 = Math.sin(back) * rr2 * view.flatten;
      var cy = H * (0.5 + view.centerY);
      return { x: x + px + W / 2, y: y + py + cy, x2: x2 + px + W / 2, y2: y2 + py + cy, depth: Math.sin(s.a) };
    }

    function drawStar(s, p) {
      var depthScale = 0.6 + (p.depth + 1) * 0.2;
      var twinkle = 0.84 + 0.16 * Math.sin(t * 2.2 + s.tw);
      var size = s.size * depthScale * 1.75;
      var base = (mode === "bang" ? s.alive : 1) * twinkle * (0.68 + depthScale * 0.4);
      if (reduce) base *= 0.9;
      if (mode === "bang") {
        var dx = p.x - W / 2, dy = p.y - H / 2;
        ctx.globalAlpha = base * 0.55;
        ctx.strokeStyle = "#ffe9b8";
        ctx.lineWidth = Math.max(0.6, size * 0.4);
        ctx.beginPath();
        ctx.moveTo(p.x, p.y);
        ctx.lineTo(p.x - dx * 0.12, p.y - dy * 0.12);
        ctx.stroke();
      } else if (!reduce && spin > 1.6) {
        ctx.globalAlpha = base * 0.22 * Math.min(3, spin);
        ctx.strokeStyle = "#ffe9b8";
        ctx.lineWidth = Math.max(0.5, size * 0.22);
        ctx.beginPath();
        ctx.moveTo(p.x, p.y);
        ctx.lineTo(p.x2, p.y2);
        ctx.stroke();
      }
      ctx.globalAlpha = base;
      ctx.drawImage(sprites[s.ci], p.x - size / 2, p.y - size / 2, size, size);
    }

    function drawCore() {
      var pulse = 1 + Math.sin(t * 1.7) * 0.035 + (spin - 1) * 0.018;
      var cs = R * view.coreScale * pulse;
      var cy = H * (0.5 + view.centerY);
      ctx.globalAlpha = mode === "bang" ? 0.2 : 1;
      ctx.drawImage(coreSprite, W / 2 - cs / 2, cy - cs / 2, cs, cs);
      ctx.globalAlpha = 1;
      ctx.beginPath();
      ctx.fillStyle = "rgba(255,255,255,.95)";
      ctx.arc(W / 2, cy, Math.max(1.5, R * 0.011), 0, Math.PI * 2);
      ctx.fill();
    }

    function frame(now) {
      if (!active) return;
      var raw = last ? (now - last) / 1000 : 0.016;
      if (!last) last = now;
      var dt = Math.min(0.05, raw);
      last = now;
      t += dt;

      // fps sample uses real frame time (not the clamped step)
      frameAcc += raw; frameN++;
      if (frameN >= 45) {
        fps = frameN / frameAcc;
        frameAcc = 0; frameN = 0;
        if (fps < 38 && quality > 0.5 && starCount > 1500) {
          quality = 0.6;
          starCount = Math.round(maxStars * quality);
          seed();
        }
      }

      spin += (targetSpin - spin) * Math.min(1, dt * 3.4);

      if (mode === "bang") {
        bangT += dt;
        var fadeAfter = 1.15;
        for (var bi = 0; bi < stars.length; bi++) {
          var bs = stars[bi];
          bs.rn += bs.fly * 0.85 * dt;
          bs.alive = Math.max(0, 1 - Math.max(0, bangT - fadeAfter) * 1.4);
        }
      } else if (mode === "reform") {
        reformT += dt;
        var k = Math.min(1, reformT / 1.2);
        var ease = 1 - Math.pow(1 - k, 3);
        for (var ri = 0; ri < stars.length; ri++) stars[ri].rn = stars[ri].base * (1.4 - 0.4 * ease);
        if (k >= 1) { mode = "orbit"; }
      }

      ctx.globalCompositeOperation = "source-over";
      ctx.fillStyle = "#04060f";
      ctx.fillRect(0, 0, W, H);
      ctx.fillStyle = nebGrad;
      ctx.fillRect(0, 0, W, H);
      ctx.globalCompositeOperation = "lighter";

      if (hazeSprite && mode !== "bang") {
        ctx.save();
        ctx.translate(W / 2, H / 2);
        ctx.rotate(t * 0.035 * spin);
        ctx.globalAlpha = 0.7;
        var hs = R * 4.8;
        ctx.drawImage(hazeSprite, -hs / 2, -hs / 2, hs, hs);
        ctx.restore();
        ctx.globalAlpha = 1;
      }

      var i, p;
      for (i = 0; i < dust.length; i++) {
        var u = dust[i];
        p = posOf(u, dt);
        ctx.globalAlpha = 0.05 + 0.05 * (1 - u.rn);
        var ds = u.size * 2.4 * (0.7 + p.depth * 0.3);
        ctx.drawImage(sprites[0], p.x - ds / 2, p.y - ds / 2, ds, ds);
      }

      for (i = 0; i < stars.length; i++) positions[i] = posOf(stars[i], dt);
      for (i = 0; i < stars.length; i++) if (positions[i].depth <= 0) drawStar(stars[i], positions[i]);
      drawCore();
      for (i = 0; i < stars.length; i++) if (positions[i].depth > 0) drawStar(stars[i], positions[i]);

      if (ring > 0.001) {
        ring += dt * 1.4;
        ctx.globalAlpha = Math.max(0, 1 - ring / 1.7) * 0.75;
        ctx.strokeStyle = "rgba(255,232,180,.9)";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(W / 2, H / 2, ring * R * 2.8, 0, Math.PI * 2);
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

    function start() {
      if (running) return;
      running = true;
      last = 0;
      raf = requestAnimationFrame(frame);
    }
    function stop() {
      running = false;
      if (raf) cancelAnimationFrame(raf);
      raf = 0;
    }

    seed();
    buildSprites();
    buildHaze();
    resize();
    start();

    if (document.addEventListener) {
      document.addEventListener("visibilitychange", function () {
        if (document.hidden) { stop(); }
        else if (active) { start(); }
      });
    }

    return {
      resize: resize,
      setPointer: function (x, y, on) { pointer.x = x; pointer.y = y; pointer.active = !!on; },
      setView: function (v) {
        if (!v) return;
        if (typeof v.flatten === "number") view.flatten = v.flatten;
        if (typeof v.coreScale === "number") view.coreScale = v.coreScale;
        if (typeof v.centerY === "number") view.centerY = v.centerY;
        if (typeof v.starCount === "number" && v.starCount !== starCount) {
          maxStars = v.starCount; starCount = v.starCount; quality = 1; seed();
        }
      },
      setPalette: function (p) { palette = PALETTES[p] ? p : "gold"; buildSprites(); },
      setStarCount: function (n) { maxStars = n; starCount = n; quality = 1; seed(); },
      setActive: function (v) {
        active = !!v;
        if (active) {
          if (mode === "reform") {
            mode = "orbit";
            for (var i = 0; i < stars.length; i++) stars[i].rn = stars[i].base;
          }
          resize();
          start();
        } else {
          stop();
        }
      },
      nudge: function (da) {
        for (var i = 0; i < stars.length; i++) stars[i].a += da;
        for (var j = 0; j < dust.length; j++) dust[j].a += da;
      },
      spinUp: function () { if (mode === "orbit") targetSpin = 10; },
      idle: function () { if (mode === "orbit") targetSpin = 1; },
      bang: function () {
        if (mode === "bang") return;
        mode = "bang";
        targetSpin = 0.2;
        flash = 1;
        ring = 0.01;
        bangT = 0;
        for (var i = 0; i < stars.length; i++) stars[i].alive = 1;
      },
      reform: function () {
        mode = "reform";
        reformT = 0;
        targetSpin = 1;
        flash = 0;
        ring = 0;
        seed();
        for (var i = 0; i < stars.length; i++) stars[i].rn = stars[i].base * 1.4;
      },
      stats: function () {
        return { stars: stars.length, spin: spin, mode: mode, w: W, h: H, fps: Math.round(fps), quality: quality, active: active };
      }
    };
  }

  window.__createGalaxy = create;
})();
