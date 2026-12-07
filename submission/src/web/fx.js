/* ===== Star burst FX: shockwave + radial star explosion + flash ===== */
(function () {
  "use strict";

  var COLORS = ["#ffd479", "#fff6df", "#8fd3ff", "#ffb4c8"];

  function sprite(color, size) {
    var c = document.createElement("canvas");
    c.width = c.height = size;
    var g = c.getContext("2d");
    var r = size / 2;
    var grad = g.createRadialGradient(r, r, 0, r, r, r);
    grad.addColorStop(0, color);
    grad.addColorStop(0.35, color);
    grad.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = grad;
    g.fillRect(0, 0, size, size);
    return c;
  }

  function attach(frame) {
    var canvas = document.createElement("canvas");
    canvas.className = "fx-canvas";
    canvas.setAttribute("aria-hidden", "true");
    frame.appendChild(canvas);
    var ctx = canvas.getContext("2d");
    var W = 0, H = 0, dpr = 1;
    var sprites = COLORS.map(function (c) { return sprite(c, 32); });
    var parts = [], rings = [], flash = 0, flashX = 0, flashY = 0, running = false, last = 0;

    function resize() {
      var r = frame.getBoundingClientRect();
      dpr = Math.min(2, window.devicePixelRatio || 1);
      W = Math.max(1, r.width);
      H = Math.max(1, r.height);
      canvas.width = Math.round(W * dpr);
      canvas.height = Math.round(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    if (window.ResizeObserver) new ResizeObserver(resize).observe(frame);
    window.addEventListener("resize", resize);
    resize();

    function burst(x, y, opts) {
      var scale = (opts && opts.scale) || 1;
      var dense = Math.round((W > 700 ? 170 : 96) * scale);
      for (var i = 0; i < dense; i++) {
        var a = Math.random() * Math.PI * 2;
        var sp = 140 + Math.random() * 720;
        parts.push({
          x: x, y: y,
          vx: Math.cos(a) * sp,
          vy: Math.sin(a) * sp * 0.92,
          life: 0,
          ttl: 0.55 + Math.random() * 0.75,
          size: 1.0 + Math.random() * 2.6,
          color: COLORS[i % COLORS.length],
          sprite: sprites[i % sprites.length],
          drag: 0.965 + Math.random() * 0.02
        });
      }
      // a slower "ember" ring of big soft stars
      for (var j = 0; j < Math.round(16 * scale); j++) {
        var a2 = (Math.PI * 2 * j) / 16 + Math.random() * 0.2;
        var sp2 = 40 + Math.random() * 70;
        parts.push({
          x: x, y: y,
          vx: Math.cos(a2) * sp2,
          vy: Math.sin(a2) * sp2,
          life: 0,
          ttl: 1.1 + Math.random() * 0.5,
          size: 3.4 + Math.random() * 3,
          color: COLORS[j % 2],
          sprite: sprites[j % 2],
          drag: 0.985
        });
      }
      if (!opts || opts.rings !== false) {
        rings.push({ r: 6, a: 0.95, w: 2.5, sp: 760, x: x, y: y });
        rings.push({ r: 2, a: 0.55, w: 8, sp: 430, x: x, y: y });
      }
      flash = 1; flashX = x; flashY = y;
      if (!running) { running = true; last = 0; requestAnimationFrame(tick); }
    }

    function tick(now) {
      if (!last) last = now;
      var dt = Math.min(0.05, (now - last) / 1000);
      last = now;

      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.globalCompositeOperation = "source-over";
      ctx.clearRect(0, 0, W, H);
      ctx.globalCompositeOperation = "lighter";

      // flash
      if (flash > 0.001) {
        var fg = ctx.createRadialGradient(flashX, flashY, 0, flashX, flashY, Math.max(W, H) * 0.55);
        fg.addColorStop(0, "rgba(255,248,228," + (0.6 * flash) + ")");
        fg.addColorStop(0.4, "rgba(255,212,121," + (0.18 * flash) + ")");
        fg.addColorStop(1, "rgba(255,212,121,0)");
        ctx.fillStyle = fg;
        ctx.fillRect(0, 0, W, H);
        flash *= Math.pow(0.02, dt);
      }

      // shockwave rings
      for (var i = rings.length - 1; i >= 0; i--) {
        var rg = rings[i];
        rg.r += rg.sp * dt;
        rg.a *= Math.pow(0.12, dt);
        if (rg.a < 0.01) { rings.splice(i, 1); continue; }
        ctx.beginPath();
        ctx.arc(rg.x, rg.y, rg.r, 0, Math.PI * 2);
        ctx.strokeStyle = "rgba(255,226,168," + rg.a + ")";
        ctx.lineWidth = rg.w;
        ctx.stroke();
      }

      // particles
      for (var k = parts.length - 1; k >= 0; k--) {
        var p = parts[k];
        p.life += dt;
        if (p.life >= p.ttl) { parts.splice(k, 1); continue; }
        p.vx *= Math.pow(p.drag, dt * 60);
        p.vy *= Math.pow(p.drag, dt * 60);
        p.vy += 26 * dt;
        p.x += p.vx * dt;
        p.y += p.vy * dt;
        var t = p.life / p.ttl;
        var alpha = t < 0.12 ? t / 0.12 : Math.pow(1 - t, 1.6);
        var s = p.size * (1 + t * 1.4) * 2.2;
        ctx.globalAlpha = Math.max(0, Math.min(1, alpha * 0.5));
        ctx.strokeStyle = p.color;
        ctx.lineWidth = Math.max(0.6, p.size * 0.7);
        ctx.beginPath();
        ctx.moveTo(p.x, p.y);
        ctx.lineTo(p.x - p.vx * 0.045, p.y - p.vy * 0.045);
        ctx.stroke();
        ctx.globalAlpha = Math.max(0, Math.min(1, alpha));
        ctx.drawImage(p.sprite, p.x - s / 2, p.y - s / 2, s, s);
      }
      ctx.globalAlpha = 1;
      ctx.globalCompositeOperation = "source-over";

      if (parts.length || rings.length || flash > 0.001) {
        requestAnimationFrame(tick);
      } else {
        running = false;
        last = 0;
        ctx.clearRect(0, 0, W, H);
      }
    }

    return {
      burst: function (x, y, opts) {
        var cx = x == null ? W * 0.5 : x;
        var cy = y == null ? H * 0.62 : y;
        if (opts && opts.fromBottom) cy = H - 70;
        burst(cx, cy, opts);
      },
      resize: resize
    };
  }

  window.__createStarFX = attach;
})();
