/* ===== Starwish shader galaxy (original implementation, WebGL1) =====
   Real-time procedural spiral: log-spiral arm density, value-noise dust,
   warm bulge, blue outer disc, pink emission knots, star sparkle, flash.
   Not copied from any AGPL project — the technique is public-domain math. */
(function () {
  "use strict";

  var VS = [
    "attribute vec2 aPos;",
    "void main(){ gl_Position = vec4(aPos, 0.0, 1.0); }"
  ].join("\n");

  var FS = [
    "precision highp float;",
    "uniform vec2 uRes;",
    "uniform float uTime;",
    "uniform float uSpin;",
    "uniform vec2 uPointer;",
    "uniform float uFlash;",
    "uniform float uFlatten;",
    "",
    "float hash(vec2 p){ p = fract(p*vec2(123.34, 456.21)); p += dot(p, p+45.32); return fract(p.x*p.y); }",
    "float vnoise(vec2 p){",
    "  vec2 i = floor(p), f = fract(p);",
    "  f = f*f*(3.0-2.0*f);",
    "  float a = hash(i), b = hash(i+vec2(1.0,0.0)), c = hash(i+vec2(0.0,1.0)), d = hash(i+vec2(1.0,1.0));",
    "  return mix(mix(a,b,f.x), mix(c,d,f.x), f.y);",
    "}",
    "float fbm(vec2 p){",
    "  float v = 0.0, a = 0.5;",
    "  for(int i=0;i<4;i++){ v += a*vnoise(p); p = p*2.03 + 11.7; a *= 0.5; }",
    "  return v;",
    "}",
    "",
    "void main(){",
    "  vec2 uv = (gl_FragCoord.xy - 0.5*uRes) / min(uRes.x, uRes.y);",
    "  uv.y /= uFlatten;",
    "  float r = length(uv);",
    "  float ang = atan(uv.y, uv.x);",
    "  float t = uTime * 0.06 * max(uSpin, 0.2);",
    "",
    "  // three logarithmic arms",
    "  float arms = 0.0;",
    "  for(int i=0;i<3;i++){",
    "    float a = ang + t + float(i)*2.0944;",
    "    float d = sin(a - log(r + 0.06) * 3.1);",
    "    arms += pow(0.5 + 0.5*d, 14.0);",
    "  }",
    "  float disc = smoothstep(1.05, 0.08, r);",
    "  float armMask = arms * disc;",
    "",
    "  float n = fbm(uv*3.4 + vec2(t*1.4, -t));",
    "  float dust = smoothstep(0.42, 0.78, n);",
    "",
    "  vec3 coreCol = vec3(1.0, 0.93, 0.76);",
    "  vec3 midCol  = vec3(1.0, 0.80, 0.52);",
    "  vec3 outCol  = vec3(0.52, 0.64, 1.0);",
    "  vec3 col = mix(midCol, outCol, smoothstep(0.12, 0.85, r));",
    "  col = mix(coreCol, col, smoothstep(0.02, 0.28, r));",
    "",
    "  float em = armMask * (0.9 + 0.5*n) + disc * 0.12;",
    "  em *= 1.0 - dust * 0.72;",
    "",
    "  // pink emission knots along the arms",
    "  float knots = smoothstep(0.66, 0.95, fbm(uv*11.0 + 3.1)) * armMask;",
    "  vec3 emis = vec3(1.0, 0.42, 0.66) * knots * 0.9 + vec3(0.62, 0.45, 1.0) * knots * 0.35;",
    "",
    "  float glow = exp(-r*14.0)*1.15 + exp(-r*4.0)*0.18;",
    "",
    "  // star sparkle (hashed cells)",
    "  float star = 0.0;",
    "  vec2 g1 = floor(uv * 260.0); float h1 = hash(g1);",
    "  star += step(0.994, h1) * (0.55 + 0.45*sin(uTime*2.6 + h1*6.283));",
    "  vec2 g2 = floor(uv * 520.0 + 17.0); float h2 = hash(g2);",
    "  star += step(0.9975, h2) * 0.7 * (0.5 + 0.5*sin(uTime*3.1 + h2*6.283));",
    "  star *= disc;",
    "",
    "  vec3 outc = col * em + vec3(glow) + emis + vec3(star) * 1.25;",
    "",
    "  // pointer parallax highlight",
    "  vec2 pu = (uPointer - 0.5*uRes) / min(uRes.x, uRes.y);",
    "  pu.y /= uFlatten;",
    "  float pd = length(uv - pu);",
    "  outc += vec3(1.0, 0.85, 0.6) * exp(-pd*6.0) * 0.05;",
    "",
    "  outc *= smoothstep(1.0, 0.30, r*0.92);",
    "  outc += vec3(1.0, 0.95, 0.85) * uFlash * exp(-r*2.2);",
    "  gl_FragColor = vec4(outc, 1.0);",
    "}"
  ].join("\n");

  function create(canvas, opts) {
    opts = opts || {};
    var gl = canvas.getContext("webgl", { alpha: false, antialias: false, preserveDrawingBuffer: false })
          || canvas.getContext("experimental-webgl");
    if (!gl) return null;

    function compile(type, src) {
      var sh = gl.createShader(type);
      gl.shaderSource(sh, src);
      gl.compileShader(sh);
      if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
        console.warn(gl.getShaderInfoLog(sh));
        return null;
      }
      return sh;
    }
    var vs = compile(gl.VERTEX_SHADER, VS), fs = compile(gl.FRAGMENT_SHADER, FS);
    if (!vs || !fs) return null;
    var prog = gl.createProgram();
    gl.attachShader(prog, vs); gl.attachShader(prog, fs); gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return null;
    gl.useProgram(prog);

    var buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 1,-1, -1,1, 1,1]), gl.STATIC_DRAW);
    var aPos = gl.getAttribLocation(prog, "aPos");
    gl.enableVertexAttribArray(aPos);
    gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);

    var U = {
      res: gl.getUniformLocation(prog, "uRes"),
      time: gl.getUniformLocation(prog, "uTime"),
      spin: gl.getUniformLocation(prog, "uSpin"),
      pointer: gl.getUniformLocation(prog, "uPointer"),
      flash: gl.getUniformLocation(prog, "uFlash"),
      flatten: gl.getUniformLocation(prog, "uFlatten")
    };

    var W = 1, H = 1, scale = opts.scale || 0.75;
    var t = 0, spin = 1, target = 1, flash = 0;
    var pointer = { x: 0, y: 0 };
    var active = false, raf = 0, last = 0;

    function resize() {
      var r = canvas.getBoundingClientRect();
      if (r.width < 2 || r.height < 2) return;
      W = Math.round(r.width * scale);
      H = Math.round(r.height * scale);
      if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; }
      gl.viewport(0, 0, W, H);
    }

    function frame(now) {
      if (!active) return;
      var dt = last ? Math.min(0.05, (now - last) / 1000) : 0.016;
      last = now;
      t += dt;
      spin += (target - spin) * Math.min(1, dt * 3.2);
      flash *= Math.pow(0.2, dt);

      gl.uniform2f(U.res, canvas.width, canvas.height);
      gl.uniform1f(U.time, t);
      gl.uniform1f(U.spin, spin);
      gl.uniform2f(U.pointer, pointer.x * scale, pointer.y * scale);
      gl.uniform1f(U.flash, flash);
      gl.uniform1f(U.flatten, opts.flatten || 0.66);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);

      raf = requestAnimationFrame(frame);
    }

    function start() { if (active) return; active = true; last = 0; raf = requestAnimationFrame(frame); }
    function stop() { active = false; if (raf) cancelAnimationFrame(raf); raf = 0; }

    resize();
    start();

    return {
      resize: resize,
      setPointer: function (x, y) { pointer.x = x; pointer.y = y; },
      setActive: function (v) { if (v) { resize(); start(); } else stop(); },
      spinUp: function () { target = 9; },
      idle: function () { target = 1; },
      bang: function () { flash = 1; target = 0.3; },
      reform: function () { flash = 0; target = 1; },
      stats: function () { return { w: W, h: H, spin: spin, flash: flash }; }
    };
  }

  window.__createShaderGalaxy = create;
})();
