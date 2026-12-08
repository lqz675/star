/* 心愿树 · 许愿屏入口：卡片内嵌 wishtree.html，保留树上的全部功能 */
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var KEY = "wish-tree-wishes-v1";

  window.__wishTree = {
    hang: function (text) {
      try {
        var list = JSON.parse(localStorage.getItem(KEY) || "[]");
        if (!Array.isArray(list)) list = [];
        list.unshift(String(text).slice(0, 24));
        localStorage.setItem(KEY, JSON.stringify(list.slice(0, 12)));
        if (window.__sprite) window.__sprite.gain(5);
      } catch (e) {}
    }
  };

  function openTree() {
    var modal = $("treeModal"), frame = $("treeFrame");
    if (!modal || !frame) return;
    frame.style.width = "100%";
    frame.style.height = "100%";
    if (!frame.src || frame.src === "about:blank") frame.src = "/static/wishtree.html";
    modal.classList.remove("hidden");
  }
  function closeTree() {
    var modal = $("treeModal"), frame = $("treeFrame");
    if (frame) frame.src = "about:blank"; // 停止音乐与动画
    if (modal) modal.classList.add("hidden");
  }

  function boot() {
    var btn = $("treeBtn"), close = $("treeClose"), modal = $("treeModal");
    if (!btn || !modal) return;
    btn.addEventListener("click", openTree);
    if (close) close.addEventListener("click", closeTree);
    modal.addEventListener("click", function (e) { if (e.target === modal) closeTree(); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !modal.classList.contains("hidden")) closeTree();
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
