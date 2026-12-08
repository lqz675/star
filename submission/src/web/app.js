/* ===== Starwish: three-screen flow (intro → wish → me) ===== */
(function () {
  "use strict";

  var $ = function (id) { return document.getElementById(id); };
  var GL = { star: "✦", moon: "☾", bloom: "❋" };
  var WISH_GL = { luck: "✦", wealth: "◈", love: "❀" };
  var SWATCH = { gold: "#ffd479", ice: "#8fd3ff", rose: "#ffb4c8" };
  var PALETTE = { gold: "gold", ice: "ice", rose: "ember" };
  var NAMES = {
    luck: "好运", wealth: "暴富", love: "心动",
    gold: "金色", ice: "星蓝", rose: "霞粉",
    star: "星星", moon: "月亮", bloom: "花开"
  };

  var state = {
    wish: localStorage.getItem("o4_wish") || "luck",
    color: localStorage.getItem("o4_color") || "gold",
    symbol: localStorage.getItem("o4_symbol") || "star",
    userId: getUserId(),
    activity: null,
    chance: null,
    busy: false,
    last: null,
    album: loadAlbum(),
    history: loadHistory(),
    screen: "intro"
  };

  var fxBoom = null;
  var modalMode = 'result';

  function getUserId() {
    var id = localStorage.getItem("o4_user_id");
    if (!id) {
      id = "web_" + Date.now().toString(36) + "_" + Math.random().toString(36).slice(2, 8);
      localStorage.setItem("o4_user_id", id);
    }
    return id;
  }
  function loadAlbum() {
    try {
      var raw = JSON.parse(localStorage.getItem("o4_album") || "null");
      if (raw && Array.isArray(raw.sigils)) return { sigils: raw.sigils.slice(-12), days: raw.days || [], streak: raw.streak || 1, last: raw.last || "" };
    } catch (e) {}
    return { sigils: [], days: [], streak: 1, last: "" };
  }
  function saveAlbum() {
    try { localStorage.setItem("o4_album", JSON.stringify(state.album)); } catch (e) {}
  }
  function loadHistory() {
    try {
      var raw = JSON.parse(localStorage.getItem("o4_history") || "[]");
      return Array.isArray(raw) ? raw.slice(-20) : [];
    } catch (e) { return []; }
  }
  function saveHistory() {
    try { localStorage.setItem("o4_history", JSON.stringify(state.history.slice(-20))); } catch (e) {}
  }
  function dayKey(d) {
    d = d || new Date();
    return d.getFullYear() + "-" + (d.getMonth() + 1) + "-" + d.getDate();
  }
  function api(path, options) {
    return fetch(path, options).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (body) {
        if (!res.ok) { var err = new Error(body.message || ("HTTP " + res.status)); err.status = res.status; throw err; }
        return body;
      });
    });
  }

  /* ---------- screen manager ---------- */
  function showScreen(name) {
    state.screen = name;
    document.body.className = document.body.className
      .replace(/\bscreen-\w+\b/g, "").trim() + " screen-" + name;
    ["Intro", "Wish", "Me"].forEach(function (n) {
      var el = $("screen" + n);
      if (el) el.classList.toggle("active", n.toLowerCase() === name);
    });
    if (window.__galaxy) window.__galaxy.setActive(name !== "me");
  }

  /* ---------- segs ---------- */
  function layoutSeg(seg) {
    var thumb = seg.querySelector(".seg-thumb");
    var active = seg.querySelector('[aria-checked="true"]');
    if (!thumb || !active) return;
    thumb.style.width = active.offsetWidth + "px";
    thumb.style.transform = "translateX(" + (active.offsetLeft - 4) + "px)";
  }
  function layoutAll() { document.querySelectorAll(".seg").forEach(layoutSeg); }

  function bindSegs() {
    // collapsible sigil card: opened from the galaxy core
    (function bindCard() {
      var wrap = $("cardWrap"), hotspot = $("coreHotspot"), scrim = $("cardScrim"), close = $("cardClose");
      if (!wrap) return;
      function setCard(open) {
        wrap.classList.toggle("collapsed", !open);
        if (hotspot) hotspot.classList.toggle("gone", open);
        if (scrim) scrim.classList.toggle("hidden", !open);
      }
      if (hotspot) hotspot.addEventListener("click", function () { setCard(true); });
      if (scrim) scrim.addEventListener("click", function () { setCard(false); });
      if (close) close.addEventListener("click", function () { setCard(false); });
      document.addEventListener("keydown", function (e) { if (e.key === "Escape") setCard(false); });
      setCard(false);
    })();

    document.querySelectorAll(".seg").forEach(function (seg) {
      var group = seg.dataset.group;
      seg.querySelectorAll(".seg-item").forEach(function (item) {
        item.addEventListener("click", function () {
          seg.querySelectorAll(".seg-item").forEach(function (x) { x.setAttribute("aria-checked", "false"); });
          item.setAttribute("aria-checked", "true");
          state[group] = item.dataset.value;
          localStorage.setItem("o4_" + group, state[group]);
          layoutSeg(seg);
          renderSigil();
          if (group === "color" && window.__starwishPalette) {
            window.__starwishPalette(PALETTE[state.color] || "gold");
          }
        });
      });
    });
  }

  function renderSigil() {
    var text = NAMES[state.wish] + " · " + NAMES[state.color] + " · " + NAMES[state.symbol];
    var line = $("sigilLine");
    if (line) line.innerHTML = "本次星愿符 <strong>" + text + "</strong>";

    if ($("orbWishGlyph")) $("orbWishGlyph").textContent = WISH_GL[state.wish];
    if ($("orbWishName")) $("orbWishName").textContent = NAMES[state.wish];
    if ($("orbSymbolGlyph")) $("orbSymbolGlyph").textContent = GL[state.symbol];
    if ($("orbSymbolName")) $("orbSymbolName").textContent = NAMES[state.symbol];
    if ($("orbColor")) {
      var c = SWATCH[state.color];
      var orb = $("orbColor");
      orb.style.background = "radial-gradient(circle at 34% 26%, #fff8e6, " + c + " 34%, " + c + " 56%, #090d18 100%)";
      orb.style.boxShadow = "inset -10px -14px 26px rgba(0,0,0,.55), 0 0 44px " + c + "66";
    }
    if ($("orbColorName")) $("orbColorName").textContent = NAMES[state.color];

    document.querySelectorAll(".pick-modal").forEach(function (m) {
      m.querySelectorAll(".pick-opt").forEach(function (b) {
        b.setAttribute("aria-checked", b.dataset.value === state[m.dataset.group] ? "true" : "false");
      });
    });
  }

  function openPick(group) {
    var m = $("pick" + group.charAt(0).toUpperCase() + group.slice(1));
    if (!m) return;
    renderSigil();
    m.classList.remove("hidden");
  }

  function renderChance() {
    var left = state.chance;
    var el = $("chanceText");
    if (el) el.textContent = left == null ? "读取中…" : (left > 0 ? "今日剩余 " + left + " 次" : "今日星愿已用完");
    var btn = $("drawBtn"), label = $("drawLabel");
    if (btn && label) {
      btn.disabled = state.busy || (left != null && left <= 0) || (state.activity && state.activity.status !== "open");
      label.textContent = (left === 0 ? "今日已许完" : "许下星愿");
    }
    var badge = $("avatarBadge");
    if (badge) badge.textContent = String(state.history.length);
  }

  /* ---------- boom + modal ---------- */
  function playBoom(x, y) {
    var boom = $("boom");
    if (!boom) return;
    boom.classList.remove("hidden");
    if (fxBoom) fxBoom.burst(x, y);
    var flash = $("boomFlash");
    if (flash) { flash.classList.add("on"); setTimeout(function () { flash.classList.remove("on"); }, 460); }
    var frame = $("frame");
    if (frame) { frame.classList.add("fx-shake"); setTimeout(function () { frame.classList.remove("fx-shake"); }, 420); }
    setTimeout(function () { boom.classList.add("hidden"); }, 950);
  }

  function showResult(tier, kind) {
    var card = $("resultCard"), modal = $("resultModal");
    if (!card || !modal) return;
    var sigil = GL[state.symbol] + " " + NAMES[state.wish] + " · " + NAMES[state.color] + " · " + NAMES[state.symbol];
    var html = "";
    if (kind === "no_chances") {
      html = '<p class="rk">今日星愿已用完</p><h3>明天再来</h3><p class="body">每天 0 点刷新机会，今天的星愿已经收好了。</p>';
    } else if (kind === "closed") {
      html = '<p class="rk">活动不在开放时间</p><h3>星池暂时关闭</h3>';
    } else if (kind === "network") {
      html = '<p class="rk">星愿信号有点弱</p><h3>没有收到服务器的结果</h3><p class="body">页面不会显示假中奖，请稍后重试。</p>';
    } else if (tier) {
      var rw = tier.reward || {};
      var val = rw.currency ? rw.value + " " + rw.currency : String(rw.value);
      html = '<p class="rk">星光应愿</p><p class="rsig">' + sigil + '</p><h3>' + prizeName(tier) + "</h3>" +
        '<p class="body">你抽中了 ' + prizeName(tier) + "（" + val + "）。权益已放入你的账户。</p>";
    } else {
      var sold = (state.activity.tiers || []).length && (state.activity.tiers || []).every(function (x) { return x.stock_left != null && x.stock_left <= 0; });
      html = sold
        ? '<p class="rk">名额已抢光</p><h3>这份礼物刚刚被抢光了</h3><p class="body">星光没有落空，下一次还有机会。</p>'
        : '<p class="rk">星愿还在路上</p><p class="rsig">' + sigil + '</p><h3>这次没有抽中</h3><p class="body">星光会把好运留在你身边，愿你今天遇到的都是好消息。</p>';
    }
    if (html.indexOf("result-glyph") < 0) {
      html = '<div class="result-glyph">' + GL[state.symbol] + "</div>" + html;
    }
    card.innerHTML = html;
    modalMode = "result";
    modal.classList.remove("hidden");
  }

  function closeResult() {
    var modal = $("resultModal"), card = $("resultCard");
    if (!modal || modal.classList.contains("hidden")) return;
    if (modalMode === "rules") { modal.classList.add("hidden"); return; }
    var from = card.getBoundingClientRect();
    modal.classList.add("hidden");
    setTimeout(function () { if (window.__galaxy) window.__galaxy.reform(); }, 500);
    flyMeteor(from.left + from.width / 2, from.top + from.height / 2);
  }

  function showRules() {
    var modal = $("resultModal"), card = $("resultCard");
    if (!modal || !state.activity) return;
    var tiers = state.activity.tiers || [];
    var sum = tiers.reduce(function (s, x) { return s + (Number(x.probability) || 0); }, 0);
    var lim = state.activity.limits || {};
    var rows = tiers.map(function (tier) {
      var pct = Math.round((Number(tier.probability) || 0) * 1000) / 10;
      var left = tier.stock_left == null ? tier.stock_total : tier.stock_left;
      return '<div class="rule-line"><span>' + prizeName(tier) + '</span><b>' + pct + '% · 剩 ' + left + "</b></div>";
    }).join("");
    card.innerHTML = '<div class="result-glyph">✦</div><p class="rk">概率与库存</p>' +
      '<div class="rule-list">' + rows +
      '<div class="rule-line"><span>未中奖</span><b>' + Math.round(Math.max(0, 1 - sum) * 100) + "%</b></div></div>" +
      '<p class="body">每人 ' + lim.per_user_draws + " 次机会" + (lim.per_user_wins != null ? "，最多中奖 " + lim.per_user_wins + " 次" : "") +
      "。结果由后端按公示概率与实时库存判定。</p>";
    modalMode = "rules";
    modal.classList.remove("hidden");
  }

  function flyMeteor(x, y) {
    var meteor = $("meteor"), avatar = $("avatarBtn");
    if (!meteor || !avatar) { openMe(); return; }
    var to = avatar.getBoundingClientRect();
    var dx = to.left + to.width / 2 - x;
    var dy = to.top + to.height / 2 - y;
    meteor.classList.remove("hidden");
    meteor.style.left = x + "px";
    meteor.style.top = y + "px";
    var anim = meteor.animate([
      { transform: "translate(-50%,-50%) scale(1) rotate(0deg)", opacity: 1 },
      { transform: "translate(" + dx + "px," + dy + "px) scale(.45) rotate(18deg)", opacity: .95 }
    ], { duration: 720, easing: "cubic-bezier(.35,.05,.2,1)" });
    anim.onfinish = function () {
      meteor.classList.add("hidden");
      avatar.classList.add("bump");
      setTimeout(function () { avatar.classList.remove("bump"); }, 520);
      setTimeout(openMe, 420);
    };
  }

  function openMe() {
    renderMe();
    showScreen("me");
  }

  /* ---------- draw ---------- */
  function draw() {
    if (state.busy || (state.chance != null && state.chance <= 0)) return;
    if (state.activity && state.activity.status !== "open") return;
    state.busy = true;
    renderChance();
    var btn = $("drawBtn");
    var b = btn.getBoundingClientRect();
    var x = b.left + b.width / 2, y = b.top + b.height / 2;
    playBoom(x, y);
    if (window.__galaxy) {
      window.__galaxy.spinUp();
      setTimeout(function () { if (window.__galaxy) window.__galaxy.bang(); }, 520);
    }

    var payload = null, failure = null;
    api("/api/draw", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: state.userId })
    }).then(function (data) { payload = data; })
      .catch(function (err) { failure = err; })
      .then(function () {
        setTimeout(function () {
          if (payload) {
            state.chance = payload.remaining_chances;
            var tier = (state.activity.tiers || []).find(function (x) { return x.prize_id === payload.prize_id; });
            state.last = tier || null;
            recordWish(tier);
            renderChance();
            renderMe();
            showResult(tier);
          } else if (failure && failure.status === 429) {
            state.chance = 0; renderChance(); showResult(null, "no_chances");
          } else if (failure && failure.status === 403) {
            showResult(null, "closed");
          } else {
            showResult(null, "network");
          }
          state.busy = false;
          renderChance();
          if (!payload) { refreshMe(); }
        }, location.search.indexOf("fx=hold") >= 0 ? 8000 : 1300);
      });
  }

  function recordWish(tier) {
    var key = state.wish + "|" + state.color + "|" + state.symbol;
    if (state.album.sigils.indexOf(key) < 0) state.album.sigils.push(key);
    var d = dayKey();
    if (state.album.days.indexOf(d) < 0) state.album.days.push(d);
    if (state.album.last !== d) {
      state.album.streak = state.album.last ? state.album.streak + 1 : 1;
      state.album.last = d;
    }
    saveAlbum();
    state.history.push({
      d: d,
      name: tier ? prizeName(tier) : "未中奖",
      win: !!tier,
      sigil: NAMES[state.wish] + " · " + NAMES[state.color] + " · " + NAMES[state.symbol]
    });
    saveHistory();
  }

  function prizeName(tier) {
    var i18n = tier.i18n || {};
    var key = (state.activity && state.activity.default_locale) || "zh-CN";
    if (i18n[key] && i18n[key].name) return i18n[key].name;
    for (var k in i18n) if (i18n[k] && i18n[k].name) return i18n[k].name;
    var r = tier.reward || {};
    if (r.type === "coupon") return r.value + " " + r.currency + " 券";
    if (r.type === "free_shipping") return "免邮";
    if (r.type === "points") return r.value + " 积分";
    if (r.type === "product") return r.value + " 元购";
    return "小礼品";
  }

  /* ---------- wish tree ---------- */
  var TAG_POS = [
    { left: "1%", top: "16%" }, { right: "1%", top: "22%" },
    { left: "3%", top: "38%" }, { right: "0%", top: "44%" },
    { left: "5%", top: "60%" }, { right: "3%", top: "64%" },
    { left: "8%", top: "78%" }, { right: "6%", top: "82%" }
  ];

  function openTree() {
    var modal = $("treeModal"), box = $("treeTags"), count = $("treeCount");
    if (!modal || !box) return;
    var items = state.history.slice(-8).reverse();
    box.innerHTML = items.length
      ? items.map(function (h, i) {
          var p = TAG_POS[i % TAG_POS.length];
          var pos = p.left != null ? "left:" + p.left : "right:" + p.right;
          var d = h.d.split("-");
          var dot = h.win ? "#ffd479" : "#7f8aa8";
          return '<span class="tree-tag" style="' + pos + ";top:" + p.top + ";--dot:" + dot +
            '"><b>' + h.name + '</b><small>' + d[1] + "/" + d[2] + "</small></span>";
        }).join("")
      : '<p class="tree-empty">还没有吊牌，先去许一个愿吧</p>';
    if (count) count.textContent = "已挂 " + state.history.length + " 张";
    modal.classList.remove("hidden");
  }

  function closeTree() {
    var m = $("treeModal");
    if (m) m.classList.add("hidden");
  }

  /* ---------- wish rail ---------- */
  function railPrizeColor(i) {
    return ["#ffd479", "#8fd3ff", "#9be2b0", "#ffb4c8"][i % 4];
  }

  function renderRail() {
    var a = state.activity;
    if (!a) return;
    var tiers = a.tiers || [];
    var list = $("prizeList");
    if (list) {
      list.innerHTML = tiers.map(function (t, i) {
        var odds = Math.round((Number(t.probability) || 0) * 1000) / 10;
        var left = t.stock_left == null ? t.stock_total : t.stock_left;
        var c = railPrizeColor(i);
        return '<div class="prize-row"><span class="prize-dot" style="color:' + c + ';background:' + c + '"></span>' +
          '<div><p class="prize-name">' + prizeName(t) + '</p><p class="prize-sub">剩 ' + left + ' 份</p></div>' +
          '<div class="prize-right"><span class="prize-odds">' + odds + "%</span></div></div>";
      }).join("");
    }
    var sum = tiers.reduce(function (x, t) { return x + (Number(t.probability) || 0); }, 0);
    if ($("noPrizeOdds")) $("noPrizeOdds").textContent = Math.round(Math.max(0, 1 - sum) * 100) + "%";
    var lim = (a.limits && a.limits.per_user_draws) || 3;
    if ($("heroPrize")) $("heroPrize").textContent = "本期最高奖：" + (tiers[0] ? prizeName(tiers[0]) : "—") + " · 每天 " + lim + " 次机会";
    if ($("statusText")) $("statusText").textContent = a.status === "open" ? "活动进行中 · 库存与概率实时公示" : "活动不在开放时间";

    var uniq = Array.from(new Set(state.album.sigils));
    if ($("railAlbumCount")) $("railAlbumCount").textContent = Math.min(3, uniq.length) + "/3";
    if ($("railAlbumSlots")) {
      $("railAlbumSlots").innerHTML = [0, 1, 2].map(function (i) {
        var sym = uniq[i] ? uniq[i].split("|")[2] : null;
        return '<div class="slot ' + (sym ? "filled" : "") + '">' + (sym ? GL[sym] : "·") + "</div>";
      }).join("");
    }
    if ($("railStreak")) $("railStreak").textContent = "连续 " + state.album.streak + " 天";

    if ($("railCal")) {
      var start = new Date(a.time_window.start), end = new Date(a.time_window.end);
      var days = [], cur = new Date(start.getFullYear(), start.getMonth(), start.getDate());
      var lastD = new Date(end.getFullYear(), end.getMonth(), end.getDate());
      while (cur <= lastD && days.length < 12) {
        days.push({
          d: new Date(cur),
          label: (cur.getMonth() + 1) + "/" + cur.getDate(),
          key: dayKey(cur)
        });
        cur.setDate(cur.getDate() + 1);
      }
      $("railCalRange").textContent = (start.getMonth() + 1) + "/" + start.getDate() + "–" + (end.getMonth() + 1) + "/" + end.getDate();
      $("railCal").innerHTML = days.map(function (x) {
        var done = state.album.days.indexOf(x.key) >= 0;
        var today = x.key === dayKey();
        return '<div class="cal-node ' + (done ? "done" : "") + (today ? " today" : "") +
          '"><span class="cal-ring">' + (today ? "★" : done ? "✦" : "·") + "</span><span>" + x.label + "</span></div>";
      }).join("");
    }
  }

  /* ---------- me ---------- */
  function renderMe() {
    var today = dayKey();
    var todayCount = state.history.filter(function (h) { return h.d === today; }).length;
    $("statToday").textContent = todayCount + " / " + ((state.activity && state.activity.limits && state.activity.limits.per_user_draws) || 3);
    $("statTotal").textContent = String(state.history.length);
    $("statWins").textContent = String(state.history.filter(function (h) { return h.win; }).length);
    $("statStreak").textContent = String(state.album.streak);
    var uniq = Array.from(new Set(state.album.sigils));
    $("statAlbum").textContent = Math.min(3, uniq.length) + " / 3";

    $("albumCount").textContent = Math.min(3, uniq.length) + "/3";
    $("albumSlots").innerHTML = [0, 1, 2].map(function (i) {
      var sym = uniq[i] ? uniq[i].split("|")[2] : null;
      return '<div class="slot ' + (sym ? "filled" : "") + '">' + (sym ? GL[sym] : "·") + "</div>";
    }).join("");
    var cap = $("albumCaption");
    if (cap) cap.textContent = uniq.length >= 3 ? "已解锁星河卡" : "再集 " + (3 - uniq.length) + " 种解锁星河卡";
    $("badgeGalaxy").classList.toggle("on", uniq.length >= 3);
    $("badgeEver").classList.toggle("on", state.album.streak >= 3);
    $("meNote").textContent = uniq.length >= 3
      ? "已解锁「星河卡」——今天的星愿卡会带上星河边框。"
      : "每集齐 3 种星愿符解锁「星河卡」；连续 3 天点亮「长明灯」。";

    renderCalendar();
    renderRecent();
    renderRail();
  }

  function renderCalendar() {
    var a = state.activity;
    var grid = $("calGrid"), week = $("calWeek");
    if (!grid || !a) return;
    var start = new Date(a.time_window.start);
    var end = new Date(a.time_window.end);
    var y = start.getFullYear(), m = start.getMonth();
    var first = new Date(y, m, 1);
    var daysInMonth = new Date(y, m + 1, 0).getDate();
    var pad = first.getDay();
    var labels = ["日", "一", "二", "三", "四", "五", "六"];
    week.innerHTML = labels.map(function (l) { return "<span>" + l + "</span>"; }).join("");
    $("calRange").textContent = (start.getMonth() + 1) + "/" + start.getDate() + "–" + (end.getMonth() + 1) + "/" + end.getDate();

    var cells = [];
    for (var p = 0; p < pad; p++) cells.push('<span class="cal-cell empty"></span>');
    for (var d = 1; d <= daysInMonth; d++) {
      var dt = new Date(y, m, d);
      var key = dayKey(dt);
      var inWindow = dt >= new Date(start.getFullYear(), start.getMonth(), start.getDate()) &&
                     dt <= new Date(end.getFullYear(), end.getMonth(), end.getDate());
      var lit = inWindow && state.album.days.indexOf(key) >= 0;
      var isToday = key === dayKey();
      var cls = "cal-cell" + (isToday ? " today" : "") + (lit ? " lit" : "") + (inWindow ? " in" : "");
      cells.push('<span class="' + cls + '"><b>' + d + "</b>" + (lit ? "<i>✦</i>" : "") + "</span>");
    }
    var tail = (7 - ((pad + daysInMonth) % 7)) % 7;
    for (var t = 0; t < tail; t++) cells.push('<span class="cal-cell empty"></span>');
    grid.innerHTML = cells.join("");
  }

  function renderRecent() {
    var list = $("recentList");
    if (!list) return;
    var items = state.history.slice(-4).reverse();
    $("recentCount").textContent = state.history.length + " 条";
    if (!items.length) {
      list.innerHTML = '<li class="recent-empty">还没有星愿，回到星池许一个吧。</li>';
      return;
    }
    list.innerHTML = items.map(function (h) {
      var d = h.d.split("-");
      return '<li><span class="recent-dot ' + (h.win ? "win" : "") + '">✦</span>' +
        '<span class="recent-text"><b class="recent-name">' + h.name + '</b>' +
        '<span class="recent-sigil">' + (h.sigil || "") + "</span></span>" +
        '<span class="recent-meta">' + d[1] + "/" + d[2] + "</span></li>";
    }).join("");
  }

  /* ---------- data ---------- */
  function refreshActivity() {
    return api("/api/activity").then(function (a) {
      state.activity = a;
      renderChance();
      renderRail();
      return a;
    }).catch(function () {});
  }
  function refreshMe() {
    return api("/api/me?user_id=" + encodeURIComponent(state.userId)).then(function (me) {
      state.chance = me.remaining_chances;
      renderChance();
      return me;
    }).catch(function () {});
  }

  /* ---------- boot ---------- */
  function bindHover() {
    var frame = $("frame"), sky = $("sky"), intro = $("screenIntro");
    if (!frame || !sky) return;
    var glow = document.createElement("div");
    glow.className = "hover-glow";
    frame.appendChild(glow);
    var raf = 0;
    function tilt(r, x, y) {
      var nx = x / r.width - 0.5, ny = y / r.height - 0.5;
      sky.style.transform = "perspective(900px) rotateY(" + (nx * 2.2).toFixed(2) +
        "deg) rotateX(" + (-ny * 2.2).toFixed(2) + "deg) scale(1.015)";
    }
    frame.addEventListener("pointermove", function (e) {
      var r = frame.getBoundingClientRect();
      var x = e.clientX - r.left, y = e.clientY - r.top;
      if (raf) return;
      raf = requestAnimationFrame(function () {
        raf = 0;
        glow.style.opacity = "1";
        glow.style.transform = "translate(" + x + "px," + y + "px) translate(-50%,-50%)";
        tilt(r, x, y);
      });
    }, { passive: true });
    frame.addEventListener("pointerleave", function () {
      glow.style.opacity = "0";
      sky.style.transform = "none";
    });
    if (intro) {
      intro.addEventListener("pointermove", function (e) {
        var r = intro.getBoundingClientRect();
        tilt(r, e.clientX - r.left, e.clientY - r.top);
      }, { passive: true });
      intro.addEventListener("pointerleave", function () { sky.style.transform = "none"; });
    }
    var hint = $("frameHint");
    if (hint) {
      var hide = function () { hint.classList.add("gone"); };
      setTimeout(hide, 12000);
      frame.addEventListener("pointerdown", hide, { once: true });
    }
  }

  function enterGame() {
    if (state.screen === "wish" || state.screen === "me") return;
    if (window.__starwishEnter) window.__starwishEnter();
    showScreen("wish");
    setTimeout(layoutAll, 60);
  }

  function boot() {
    // collapsible sigil card: opened from the galaxy core
    (function bindCard() {
      var wrap = $("cardWrap"), hotspot = $("coreHotspot"), scrim = $("cardScrim"), close = $("cardClose");
      if (!wrap) return;
      function setCard(open) {
        wrap.classList.toggle("collapsed", !open);
        if (hotspot) hotspot.classList.toggle("gone", open);
        if (scrim) scrim.classList.toggle("hidden", !open);
      }
      if (hotspot) hotspot.addEventListener("click", function () { setCard(true); });
      if (scrim) scrim.addEventListener("click", function () { setCard(false); });
      if (close) close.addEventListener("click", function () { setCard(false); });
      document.addEventListener("keydown", function (e) { if (e.key === "Escape") setCard(false); });
      setCard(false);
    })();

    document.querySelectorAll(".seg").forEach(function (seg) {
      var g = seg.dataset.group;
      seg.querySelectorAll(".seg-item").forEach(function (b) {
        b.setAttribute("aria-checked", b.dataset.value === state[g] ? "true" : "false");
      });
    });
    renderSigil();
    bindSegs();
    layoutAll();

    var start = $("startBtn");
    if (start) start.addEventListener("click", enterGame);
    if (location.search.indexOf("skip=1") >= 0) setTimeout(enterGame, 80);

    var treeBtn = $("treeBtn"), treeModal = $("treeModal"), treeClose = $("treeClose");
    if (treeBtn) treeBtn.addEventListener("click", openTree);
    if (treeClose) treeClose.addEventListener("click", closeTree);
    if (treeModal) treeModal.addEventListener("click", function (e) { if (e.target === treeModal) closeTree(); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeTree(); });

    var rulesBtn = $("rulesBtn");
    if (rulesBtn) rulesBtn.addEventListener("click", showRules);
    var drawBtn = $("drawBtn");
    if (drawBtn) drawBtn.addEventListener("click", draw);

    var admin = $("adminBtn");
    if (admin) admin.addEventListener("click", function () { window.location.href = "/admin"; });
    var avatar = $("avatarBtn");
    if (avatar) avatar.addEventListener("click", openMe);
    var close = $("meClose");
    if (close) close.addEventListener("click", function () { showScreen("wish"); });

    var modal = $("resultModal");
    if (modal) modal.addEventListener("click", function (e) { if (e.target === modal) closeResult(); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeResult(); });

    var boomEl = $("boom");
    if (boomEl && window.__createStarFX) fxBoom = window.__createStarFX(boomEl);

    bindHover();

    window.addEventListener("resize", function () { layoutAll(); });
    refreshActivity().then(refreshMe).then(function () { renderMe(); });

    if (location.search.indexOf("debug=1") >= 0) {
      var dbg = document.createElement("div");
      dbg.className = "perf-hud";
      document.body.appendChild(dbg);
      setInterval(function () {
        var st = window.__galaxy && window.__galaxy.stats ? window.__galaxy.stats() : null;
        if (st) dbg.textContent = st.fps + " fps · " + st.stars + " stars · " + st.mode + (st.active ? "" : " · paused");
      }, 500);
    }
    setInterval(function () { refreshActivity().then(refreshMe); }, 20000);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
