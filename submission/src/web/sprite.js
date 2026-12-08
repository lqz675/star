/* 页面小精灵「星灵」
 * 灵感来自 FabricPet（Tamagotchi 式虚拟宠物：五阶段进化、饥饿/心情、点击互动）。
 * 这里是自研的轻量版：纯 DOM + CSS，无依赖、不联网，状态存 localStorage（o4_sprite）。
 *  - 进化：蛋 → 幼崽 → 少年 → 成年 → 长者（按经验值）
 *  - 经验：许愿 +10（中奖 +20）、闯关 +40、挂心愿树吊牌 +5、摸摸 +1（每分钟最多一次）
 *  - 投喂：消耗 5 个星愿碎片（来自「星愿闯关」），回复饥饿并 +8 经验
 *  - 可拖动；点击出气泡与小面板；闯关 / 心愿树等全屏玩法里自动隐藏
 */
(function () {
  "use strict";
  var KEY = "o4_sprite", FRAG = "o4_fragments", FEED_COST = 5;
  var STAGES = [
    { name: "星灵蛋", emoji: "🥚", at: 0 },
    { name: "星灵幼崽", emoji: "🐣", at: 50 },
    { name: "星灵少年", emoji: "🐥", at: 150 },
    { name: "星灵成年", emoji: "🐾", at: 350 },
    { name: "星灵长者", emoji: "👑", at: 700 }
  ];
  var LINES = {
    idle: ["今天也要许个愿吗？", "星光在闪，我也在闪 ✦", "去闯关赢碎片吧，我想吃星星糖！", "心愿树上又多了一张吊牌～", "点我可以投喂哦"],
    hungry: ["肚子咕咕叫……想吃星愿碎片", "好饿呀，能喂我一颗碎片吗？"],
    happy: ["吃饱啦，好开心！", "嘿嘿，再摸摸我～"],
    poke: ["嗯？", "别戳啦，痒～", "我在呢 ✦"]
  };

  var S, root, face, bubble, panel, bar, hideT = 0, lastPoke = 0;

  function load() {
    var d = { xp: 0, hunger: 80, t: Date.now(), x: null, y: null };
    try { var r = JSON.parse(localStorage.getItem(KEY) || "null"); if (r && typeof r.xp === "number") d = Object.assign(d, r); } catch (e) {}
    // 离线期间饥饿缓慢下降：每 3 分钟 -1，最低 10
    var mins = Math.max(0, (Date.now() - d.t) / 180000);
    d.hunger = Math.max(10, d.hunger - mins);
    d.t = Date.now();
    return d;
  }
  function save() { S.t = Date.now(); try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {} }
  function stageIdx() { var i = 0; STAGES.forEach(function (s, k) { if (S.xp >= s.at) i = k; }); return i; }
  function frags() { return parseInt(localStorage.getItem(FRAG) || "0", 10) || 0; }
  function setFrags(n) { try { localStorage.setItem(FRAG, String(Math.max(0, n))); } catch (e) {} }
  function mood() { return S.hunger < 30 ? "hungry" : (S.hunger > 70 ? "happy" : "idle"); }
  function pick(a) { return a[Math.floor(Math.random() * a.length)]; }

  function say(text, ms) {
    if (!bubble) return;
    bubble.textContent = text; bubble.classList.add("on");
    clearTimeout(hideT);
    hideT = setTimeout(function () { bubble.classList.remove("on"); }, ms || 3200);
  }

  function render() {
    var i = stageIdx(), st = STAGES[i], next = STAGES[i + 1];
    face.textContent = st.emoji;
    root.setAttribute("data-mood", mood());
    root.setAttribute("data-stage", String(i));
    var nameEl = panel.querySelector(".sp-name"), xpEl = panel.querySelector(".sp-xp"), hEl = panel.querySelector(".sp-hunger");
    nameEl.textContent = st.name + " · " + S.xp + " 经验";
    xpEl.style.width = (next ? Math.min(100, ((S.xp - st.at) / (next.at - st.at)) * 100) : 100) + "%";
    hEl.style.width = Math.round(S.hunger) + "%";
    panel.querySelector(".sp-feed").textContent = "投喂 · " + FEED_COST + " 碎片（有 " + frags() + "）";
    panel.querySelector(".sp-feed").disabled = frags() < FEED_COST;
  }

  function gain(n, why) {
    var before = stageIdx();
    S.xp += Math.max(0, n | 0); save();
    if (stageIdx() > before) {
      root.classList.add("evolve"); setTimeout(function () { root.classList.remove("evolve"); }, 1400);
      say("进化啦！我现在是「" + STAGES[stageIdx()].name + "」✦", 4200);
    } else if (why) say(why + "，我也涨经验啦 +" + n, 2600);
    if (root) render();
  }

  function feed() {
    if (frags() < FEED_COST) { say("碎片不够啦，去「星愿闯关」赢一些吧～"); return; }
    setFrags(frags() - FEED_COST);
    S.hunger = Math.min(100, S.hunger + 40); save();
    root.classList.add("bounce"); setTimeout(function () { root.classList.remove("bounce"); }, 600);
    say(pick(LINES.happy)); gain(8);
  }

  function poke() {
    var now = Date.now();
    if (now - lastPoke > 60000) { lastPoke = now; gain(1); }
    say(S.hunger < 30 ? pick(LINES.hungry) : pick(LINES.poke));
  }

  function build() {
    root = document.createElement("div");
    root.id = "sprite"; root.setAttribute("aria-label", "页面小精灵");
    root.innerHTML =
      '<div class="sp-bubble" role="status"></div>' +
      '<div class="sp-panel"><div class="sp-name"></div>' +
      '<div class="sp-row"><span>成长</span><i><b class="sp-xp"></b></i></div>' +
      '<div class="sp-row"><span>饱腹</span><i><b class="sp-hunger"></b></i></div>' +
      '<button class="sp-feed" type="button"></button></div>' +
      '<button class="sp-body" type="button" aria-label="星灵，点击互动，可拖动"><span class="sp-face"></span></button>';
    document.body.appendChild(root);
    face = root.querySelector(".sp-face"); bubble = root.querySelector(".sp-bubble");
    panel = root.querySelector(".sp-panel"); bar = root.querySelector(".sp-body");
    root.querySelector(".sp-feed").addEventListener("click", feed);

    if (S.x != null) { root.style.left = S.x + "px"; root.style.top = S.y + "px"; root.style.right = "auto"; root.style.bottom = "auto"; }

    // 拖动 / 点击
    var drag = null;
    bar.addEventListener("pointerdown", function (e) {
      var r = root.getBoundingClientRect();
      drag = { dx: e.clientX - r.left, dy: e.clientY - r.top, x0: e.clientX, y0: e.clientY, moved: false };
      bar.setPointerCapture(e.pointerId);
    });
    bar.addEventListener("pointermove", function (e) {
      if (!drag) return;
      if (Math.abs(e.clientX - drag.x0) + Math.abs(e.clientY - drag.y0) > 5) drag.moved = true;
      if (!drag.moved) return;
      var x = Math.min(innerWidth - 60, Math.max(0, e.clientX - drag.dx)), y = Math.min(innerHeight - 60, Math.max(0, e.clientY - drag.dy));
      root.style.left = x + "px"; root.style.top = y + "px"; root.style.right = "auto"; root.style.bottom = "auto";
      S.x = x; S.y = y;
    });
    bar.addEventListener("pointerup", function () {
      if (!drag) return;
      var moved = drag.moved; drag = null;
      if (moved) { save(); return; }
      root.classList.toggle("open"); render(); poke();
    });
    document.addEventListener("pointerdown", function (e) { if (!root.contains(e.target)) root.classList.remove("open"); });

    render();
    // 饥饿缓慢下降 + 偶尔自言自语
    setInterval(function () { S.hunger = Math.max(10, S.hunger - 1); save(); render(); if (S.hunger < 30) say(pick(LINES.hungry), 3800); }, 180000);
    setInterval(function () { if (!root.classList.contains("open") && document.visibilityState === "visible") say(pick(LINES[mood()]), 3000); }, 45000);
    setTimeout(function () { say(S.xp === 0 ? "我是星灵，刚孵出来～点我看看！" : "欢迎回来 ✦"); }, 1200);
  }

  function boot() {
    S = load(); build(); save();
    window.__sprite = { gain: gain, say: say };
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();