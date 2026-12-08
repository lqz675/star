/* 星愿失窃案 · 案发现场
 * 纯 Canvas 2D 的伪 3D 房间（透视墙面 + 地板），无外部资源，运行时不联网。
 * 通关后回到许愿屏并调用既有的 /api/draw（经 window.__starwishApp.draw）。
 * 注意：「通关」只是前端体验门槛，发奖次数仍由服务端每日上限控制。
 */
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var W = 960, H = 540;
  var NEED = 3;
  var CULPRIT = "butler";

  var spots = [
    { id: "window", kind: "clue", key: true, name: "窗户", x: 160, y: 80, w: 170, h: 130,
      text: "窗锁从内侧锁得好好的，窗台一层薄灰没有任何痕迹。窃贼没有翻窗，是从门进来的——有钥匙的内部人。" },
    { id: "desk", kind: "clue", key: true, name: "书桌", x: 380, y: 215, w: 210, h: 105,
      text: "桌上只剩一圈碎玻璃，瓶座旁散落着细闪的金粉。星愿瓶外壳涂着金粉，搬动它的人身上一定会沾到。" },
    { id: "shelf", kind: "clue", key: true, name: "书架 · 钥匙登记簿", x: 690, y: 70, w: 150, h: 220,
      text: "登记簿显示，昨夜只有两人领过阁楼钥匙：厨师（21:10 送夜宵）和管家（21:30 巡夜）。园丁没有领。" },
    { id: "prints", kind: "clue", key: true, name: "地上的脚印", x: 410, y: 385, w: 230, h: 80,
      text: "一串闪着金粉的软底鞋印从书桌一路通向房门，没有泥——不是园丁那双沾泥的长靴。" },
    { id: "cook", kind: "person", name: "厨师", x: 70, y: 318, w: 110, h: 170,
      text: "厨师：「我送完夜宵就下楼了。」围裙上是面粉，双手干净，身上没有任何金粉。" },
    { id: "gardener", kind: "person", name: "园丁", x: 235, y: 330, w: 100, h: 160,
      text: "园丁：「我整晚在院子里修剪。」长靴上全是泥，阁楼楼梯却一尘不染，他没有上去过。" },
    { id: "butler", kind: "person", name: "管家", x: 790, y: 318, w: 110, h: 170,
      text: "管家：「我只是路过巡夜。」他把手背到身后——白手套的指尖和袖口，闪着一层细细的金粉。" }
  ];

  var suspects = [
    { id: "cook", name: "厨师" }, { id: "gardener", name: "园丁" }, { id: "butler", name: "管家" }
  ];

  var canvas, ctx, hover = null, found = {}, seen = {}, solved = false, t0 = 0, raf = 0, active = false;

  /* ---------- drawing ---------- */
  function poly(pts, fill) {
    ctx.beginPath();
    ctx.moveTo(pts[0][0], pts[0][1]);
    for (var i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
    ctx.closePath();
    ctx.fillStyle = fill; ctx.fill();
  }
  function box(x, y, w, h, fill, side) {
    ctx.fillStyle = fill; ctx.fillRect(x, y, w, h);
    if (side) { ctx.fillStyle = side; ctx.fillRect(x, y + h - 8, w, 8); }
  }
  function glow(s) {
    var on = hover === s.id;
    if (!on && !found[s.id] && !seen[s.id]) return;
    ctx.save();
    ctx.strokeStyle = on ? "rgba(255,212,121,.95)" : "rgba(143,211,255,.45)";
    ctx.lineWidth = on ? 3 : 1.5;
    ctx.setLineDash(on ? [] : [6, 5]);
    ctx.strokeRect(s.x - 4, s.y - 4, s.w + 8, s.h + 8);
    ctx.restore();
  }
  function person(s, body, accent, tag) {
    var cx = s.x + s.w / 2, top = s.y;
    ctx.fillStyle = "rgba(0,0,0,.35)";
    ctx.beginPath(); ctx.ellipse(cx, s.y + s.h - 4, s.w * .45, 10, 0, 0, 7); ctx.fill();
    ctx.fillStyle = body;
    ctx.beginPath();
    ctx.moveTo(cx - s.w * .38, s.y + s.h - 6);
    ctx.quadraticCurveTo(cx - s.w * .42, top + 70, cx, top + 52);
    ctx.quadraticCurveTo(cx + s.w * .42, top + 70, cx + s.w * .38, s.y + s.h - 6);
    ctx.closePath(); ctx.fill();
    ctx.fillStyle = "#e9d2b8";
    ctx.beginPath(); ctx.arc(cx, top + 30, 24, 0, 7); ctx.fill();
    ctx.fillStyle = accent; ctx.fillRect(cx - 24, top + 4, 48, 14);
    ctx.fillStyle = "rgba(255,255,255,.85)";
    ctx.font = "13px sans-serif"; ctx.textAlign = "center";
    ctx.fillText(tag, cx, s.y + s.h + 14);
  }

  function render(ts) {
    if (!active) return;
    var tt = (ts - t0) / 1000;
    ctx.clearRect(0, 0, W, H);
    // 后墙 / 侧墙 / 地板（一点透视）
    poly([[110, 40], [850, 40], [850, 305], [110, 305]], "#141c3a");
    poly([[0, 0], [110, 40], [110, 305], [0, 400]], "#0e1530");
    poly([[960, 0], [850, 40], [850, 305], [960, 400]], "#0e1530");
    poly([[0, 400], [110, 305], [850, 305], [960, 400], [960, 540], [0, 540]], "#1d2547");
    ctx.strokeStyle = "rgba(255,255,255,.05)"; ctx.lineWidth = 1;
    for (var i = 1; i < 8; i++) {
      var gx = 110 + (740 / 8) * i, bx = (960 / 8) * i - 0;
      ctx.beginPath(); ctx.moveTo(gx, 305); ctx.lineTo(bx, 540); ctx.stroke();
    }
    for (var j = 1; j < 5; j++) {
      var gy = 305 + (235 * j * j) / 25 + j * 8;
      ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(960, gy); ctx.stroke();
    }
    // 窗
    var s = byId("window");
    box(s.x, s.y, s.w, s.h, "#0a1230");
    for (var k = 0; k < 30; k++) {
      ctx.fillStyle = "rgba(255,255,255," + (0.3 + 0.5 * Math.abs(Math.sin(tt + k))) + ")";
      ctx.fillRect(s.x + 8 + (k * 53) % (s.w - 16), s.y + 8 + (k * 31) % (s.h - 16), 2, 2);
    }
    ctx.strokeStyle = "#6b7aa8"; ctx.lineWidth = 4; ctx.strokeRect(s.x, s.y, s.w, s.h);
    ctx.beginPath(); ctx.moveTo(s.x + s.w / 2, s.y); ctx.lineTo(s.x + s.w / 2, s.y + s.h); ctx.stroke();
    ctx.fillStyle = "#ffd479"; ctx.fillRect(s.x + s.w / 2 - 6, s.y + s.h / 2 - 4, 12, 8);
    glow(s);
    // 书架
    s = byId("shelf");
    box(s.x, s.y, s.w, s.h, "#2a2140");
    for (var r = 0; r < 4; r++) {
      var ry = s.y + 10 + r * 52;
      ctx.fillStyle = "#4a3a66"; ctx.fillRect(s.x + 6, ry + 40, s.w - 12, 6);
      for (var b = 0; b < 6; b++) {
        ctx.fillStyle = ["#c76b6b", "#6b9fc7", "#c7b36b", "#7bc78f", "#a18bff", "#ffb4c8"][(b + r) % 6];
        ctx.fillRect(s.x + 10 + b * 22, ry + 6 + (b % 2) * 4, 16, 34 - (b % 2) * 4);
      }
    }
    glow(s);
    // 书桌 + 碎瓶 + 金粉
    s = byId("desk");
    box(s.x, s.y + 40, s.w, 14, "#6a4a32");
    box(s.x + 14, s.y + 54, 14, 51, "#4d3524"); box(s.x + s.w - 28, s.y + 54, 14, 51, "#4d3524");
    ctx.fillStyle = "rgba(190,230,255,.55)";
    for (var g = 0; g < 7; g++) { ctx.beginPath(); ctx.moveTo(s.x + 70 + g * 12, s.y + 40); ctx.lineTo(s.x + 76 + g * 12, s.y + 22 - (g % 3) * 6); ctx.lineTo(s.x + 82 + g * 12, s.y + 40); ctx.fill(); }
    for (var d = 0; d < 26; d++) {
      ctx.fillStyle = "rgba(255,212,121," + (0.45 + 0.5 * Math.abs(Math.sin(tt * 2 + d))) + ")";
      ctx.fillRect(s.x + 20 + (d * 37) % (s.w - 40), s.y + 36 + (d * 11) % 14, 2, 2);
    }
    glow(s);
    // 脚印
    s = byId("prints");
    for (var f = 0; f < 6; f++) {
      var px = s.x + 12 + f * 38, py = s.y + 50 - f * 8 + (f % 2) * 10;
      ctx.fillStyle = "rgba(255,212,121,.55)";
      ctx.beginPath(); ctx.ellipse(px, py, 11, 18, -0.4, 0, 7); ctx.fill();
    }
    glow(s);
    // 人物
    person(byId("cook"), "#e8e8f0", "#f5f5f5", "厨师");
    glow(byId("cook"));
    person(byId("gardener"), "#4f7a4a", "#8b6a3a", "园丁");
    glow(byId("gardener"));
    s = byId("butler");
    person(s, "#1b1b2b", "#111", "管家");
    for (var m = 0; m < 10; m++) {
      ctx.fillStyle = "rgba(255,212,121," + (0.3 + 0.6 * Math.abs(Math.sin(tt * 3 + m))) + ")";
      ctx.fillRect(s.x + 14 + (m * 17) % 80, s.y + 80 + (m * 13) % 40, 2, 2);
    }
    glow(s);
    // 已找到的线索打勾
    spots.forEach(function (p) {
      if (p.key && found[p.id]) {
        ctx.fillStyle = "#ffd479"; ctx.beginPath(); ctx.arc(p.x + p.w - 6, p.y + 6, 12, 0, 7); ctx.fill();
        ctx.fillStyle = "#1a1300"; ctx.font = "bold 14px sans-serif"; ctx.textAlign = "center"; ctx.fillText("✓", p.x + p.w - 6, p.y + 11);
      }
    });
    raf = requestAnimationFrame(render);
  }

  function byId(id) { for (var i = 0; i < spots.length; i++) if (spots[i].id === id) return spots[i]; return null; }
  function count() { return Object.keys(found).length; }

  /* ---------- interaction ---------- */
  function hit(e) {
    var r = canvas.getBoundingClientRect();
    var x = (e.clientX - r.left) * (W / r.width), y = (e.clientY - r.top) * (H / r.height);
    for (var i = spots.length - 1; i >= 0; i--) {
      var p = spots[i];
      if (x >= p.x && x <= p.x + p.w && y >= p.y && y <= p.y + p.h) return p;
    }
    return null;
  }
  function inspect(p) {
    seen[p.id] = true;
    var isNew = p.key && !found[p.id];
    if (p.key) found[p.id] = true;
    $("caseTitle").textContent = (p.kind === "person" ? "询问 · " : "调查 · ") + p.name;
    $("caseText").textContent = p.text;
    var li = document.createElement("li");
    li.textContent = p.name + "：" + p.text;
    if (p.key) li.className = "key";
    var log = $("caseLog");
    var old = log.querySelector('[data-id="' + p.id + '"]');
    li.setAttribute("data-id", p.id);
    if (old) old.replaceWith(li); else log.appendChild(li);
    updateProgress();
    if (isNew && count() >= NEED) $("caseAccuse").hidden = false;
  }
  function updateProgress() {
    $("caseProgress").textContent = "线索 " + Math.min(count(), NEED) + " / " + NEED + (count() > NEED ? "+" : "");
    if (count() >= NEED && !solved) $("caseAccuse").hidden = false;
  }
  function accuse(id) {
    var box = $("caseAccuse");
    if (id === CULPRIT) {
      solved = true;
      $("caseTitle").textContent = "破案成功！";
      $("caseText").textContent = "窃贼是管家：窗锁完好说明是有钥匙的内部人；登记簿里只有厨师和管家有钥匙；金粉只沾在管家的手套和袖口上。星愿瓶已追回，星光为你多留了一次许愿机会。";
      box.innerHTML = '<div class="case-result"><button class="pill-btn" id="caseClaim">✦ 领取许愿机会</button></div>';
      $("caseClaim").addEventListener("click", claim);
    } else {
      $("caseTitle").textContent = "指认有误";
      $("caseText").textContent = "再想想：谁既有钥匙，身上又沾着金粉？可以回去询问每个人，看看他们的手和衣服。";
    }
  }
  function claim() {
    var app = window.__starwishApp;
    if (!app) return;
    leave();
    app.enterWish();
    setTimeout(function () { app.draw(); }, 400);
  }

  function enter() {
    var app = window.__starwishApp;
    if (!app) return;
    reset();
    app.showScreen("case");
    active = true; t0 = performance.now();
    cancelAnimationFrame(raf); raf = requestAnimationFrame(render);
  }
  function leave() { active = false; cancelAnimationFrame(raf); }
  function back() {
    leave();
    var app = window.__starwishApp;
    if (app) app.showScreen("intro");
  }
  function reset() {
    found = {}; seen = {}; solved = false; hover = null;
    $("caseLog").innerHTML = "";
    $("caseTitle").textContent = "点击场景开始搜证";
    $("caseText").textContent = "鼠标悬停会高亮可调查的对象。";
    var box = $("caseAccuse");
    box.hidden = true;
    box.innerHTML = '<p>线索已集齐，谁是窃贼？</p><div class="case-suspects" id="caseSuspects"></div>';
    var wrap = $("caseSuspects");
    suspects.forEach(function (s) {
      var b = document.createElement("button");
      b.className = "pill-btn"; b.textContent = s.name;
      b.addEventListener("click", function () { accuse(s.id); });
      wrap.appendChild(b);
    });
    updateProgress();
  }

  function boot() {
    canvas = $("caseCanvas");
    if (!canvas) return;
    canvas.width = W; canvas.height = H;
    ctx = canvas.getContext("2d");
    canvas.addEventListener("pointermove", function (e) {
      var p = hit(e); hover = p ? p.id : null;
      canvas.classList.toggle("hot", !!p);
    });
    canvas.addEventListener("pointerleave", function () { hover = null; canvas.classList.remove("hot"); });
    canvas.addEventListener("click", function (e) { var p = hit(e); if (p && !solved) inspect(p); });
    $("caseBack").addEventListener("click", back);
    var entry = $("caseEntry");
    if (entry) entry.addEventListener("click", enter);
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && active) back(); });
    if (location.search.indexOf("case=1") >= 0) setTimeout(enter, 120);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
