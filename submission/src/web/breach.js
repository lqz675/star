/* 星愿闯关 · FPS 小游戏入口
 * 游戏本体（breach.html，单文件 Three.js）以同源 iframe 嵌入；撤离成功时通过 postMessage 通知本页，
 * 玩家点击「领取许愿机会」后回到许愿屏并调用既有的 /api/draw。
 * 与「星愿失窃案」一致：通关只是前端体验门槛，发奖次数仍由服务端每日上限控制。
 */
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var active = false, cleared = false;

  function enter() {
    var app = window.__starwishApp;
    if (!app) return;
    cleared = false;
    $("breachClaim").hidden = true;
    $("breachStatus").textContent = "点亮 3 座促销塔并撤离";
    $("breachFrame").src = "/static/breach.html";
    active = true;
    app.showScreen("breach");
  }
  function leave() {
    active = false;
    $("breachFrame").src = "about:blank"; // 卸载游戏，停止渲染与音频
  }
  function back() {
    leave();
    var app = window.__starwishApp;
    if (app) app.showScreen("intro");
  }
  function claim() {
    var app = window.__starwishApp;
    if (!app || !cleared) return;
    leave();
    app.enterWish();
    setTimeout(function () { app.draw(); }, 400);
  }

  function boot() {
    if (!$("breachEntry")) return;
    $("breachEntry").addEventListener("click", enter);
    $("breachBack").addEventListener("click", back);
    $("breachClaim").addEventListener("click", claim);
    window.addEventListener("message", function (e) {
      if (e.origin !== location.origin || !active) return;
      if (e.source !== $("breachFrame").contentWindow) return;
      if (!e.data || e.data.type !== "breach:complete") return;
      if (cleared) return;
      cleared = true;
      if (window.__starwishApp.addFragments) window.__starwishApp.addFragments(e.data.fragments);
      if (window.__sprite) window.__sprite.gain(40, "闯关成功");
      $("breachStatus").textContent = "闯关成功 · 评级 " + String(e.data.grade || "").slice(0, 2) + " · 星愿碎片 ✦" + (e.data.fragments | 0);
      $("breachClaim").hidden = false;
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
