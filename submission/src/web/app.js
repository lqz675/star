/* ===== Starwish consumer UI (premium) — talks to the real draw service ===== */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);

  const I18N = {
    zh: {
      brand: "星愿池", lang: "EN", admin: "运营工作台",
      eyebrow: "年末大促 · 星愿互动",
      title: "星愿池", subtitle: "把愿望交给星光，抽一张年终星愿卡",
      chance: (n) => `今日剩余 ${n} 次`,
      status: { open: "活动进行中 · 库存与概率实时公示", upcoming: "活动未开始", ended: "活动已结束" },
      heroPrize: (n, c) => `本期最高奖：${n} · ${c}`,
      panelKicker: "定制星愿符", combo: "27 种组合",
      lWish: "选一个愿望", lColor: "挑一束星光", lSymbol: "盖一枚星愿符",
      wishes: { luck: "好运", wealth: "暴富", love: "心动" },
      colors: { gold: "金色", ice: "星蓝", rose: "霞粉" },
      symbols: { star: "星星", moon: "月亮", bloom: "花开" },
      sigil: "本次星愿符", fair: "愿望、星光与星符只影响星愿卡的样子，不影响中奖概率。",
      prizes: "奖品与概率", rules: "规则与概率", noPrize: "未中奖概率", left: (n) => `剩 ${n} 份`,
      album: "星愿册", albumNote: "今天用 3 种星愿符解锁「星河卡」", streak: (n) => `连续 ${n} 天`,
      cal: "星愿日历", calNote: "每天 0 点刷新机会，明天再来点亮下一颗星。",
      draw: "投下星愿", drawDone: "今日星愿已用完", drawClosed: "活动不在开放时间",
      win: "星光应愿", miss: "星愿还在路上", soldout: "名额已抢光",
      winBody: (n, v, u) => `你抽中了 ${n}（${v}）。${u}`,
      missBody: "这次没有抽中奖品。星光会把好运留在你身边，愿你今天遇到的都是好消息。",
      soldoutBody: "这份礼物刚刚被抢光了。星光没有落空，下一次还有机会。",
      noChanceBody: (n) => `明天 0 点会刷新 ${n} 次机会。现在可以生成一张星愿卡，把今天的愿望留住。`,
      errNet: "没有收到服务器的结果，页面不会显示假中奖。",
      errRetry: "重试一次", again: "再投一次", viewRules: "查看规则", share: "分享星愿卡",
      usage: { coupon: "优惠券已放入你的账户，结算时选择使用。", free_shipping: "免邮权益已放入你的账户。", points: "积分已记入你的账户，可在会员中心查看。", product: "指定商品优惠购资格已记录。", gift: "礼品资格已记录。" },
      foot: "星愿池 · 演示活动，所有奖品与数据均为虚构"
    },
    en: {
      brand: "Starwish Pool", lang: "中文", admin: "Console",
      eyebrow: "YEAR-END EVENT · WISH INTERACTION",
      title: "Starwish Pool", subtitle: "Send a wish to the stars and draw a year-end wish card",
      chance: (n) => `${n} wishes left today`,
      status: { open: "Live · stock and odds published in real time", upcoming: "Coming soon", ended: "Event ended" },
      heroPrize: (n, c) => `Top prize: ${n} · ${c}`,
      panelKicker: "Build your sigil", combo: "27 combinations",
      lWish: "Pick a wish", lColor: "Pick a starlight", lSymbol: "Stamp a sigil",
      wishes: { luck: "Luck", wealth: "Wealth", love: "Butterflies" },
      colors: { gold: "gold", ice: "ice blue", rose: "rose" },
      symbols: { star: "star", moon: "moon", bloom: "bloom" },
      sigil: "This wish sigil", fair: "The wish, starlight and sigil only change how the card looks — never the odds.",
      prizes: "Prizes & odds", rules: "Rules", noPrize: "No-prize chance", left: (n) => `${n} left`,
      album: "Wish album", albumNote: "Collect 3 sigils today to unlock the Galaxy card", streak: (n) => `${n}-day streak`,
      cal: "Wish calendar", calNote: "Chances refresh at 00:00. Come back tomorrow to light the next star.",
      draw: "Cast a wish", drawDone: "No wishes left today", drawClosed: "Not open right now",
      win: "The stars said yes", miss: "Your wish is on its way", soldout: "All prizes claimed",
      winBody: (n, v, u) => `You won ${n} (${v}). ${u}`,
      missBody: "No prize this time. May the stars keep good news close to you today.",
      soldoutBody: "That gift was just claimed. There is always a next time.",
      noChanceBody: (n) => `Chances refresh at 00:00 (${n} per day).`,
      errNet: "No result came back from the server. The page will not show a fake win.",
      errRetry: "Try again", again: "Cast again", viewRules: "Rules", share: "Share card",
      usage: { coupon: "The coupon is in your account.", free_shipping: "Free shipping is in your account.", points: "Points are in your account.", product: "The product offer is recorded.", gift: "The gift is recorded." },
      foot: "Starwish Pool · demo activity, all prizes and data are fictional"
    }
  };

  const state = {
    lang: localStorage.getItem("o4_lang") || "zh",
    wish: localStorage.getItem("o4_wish") || "luck",
    color: localStorage.getItem("o4_color") || "gold",
    symbol: localStorage.getItem("o4_symbol") || "star",
    userId: getUserId(),
    activity: null,
    chance: null,
    busy: false,
    last: null,
    album: loadAlbum(),
    result: null
  };

  var fx = null;

  const GLYPH = { star: "✦", moon: "☾", bloom: "❋" };
  const WISH_GLYPH = { luck: "✦", wealth: "◈", love: "❀" };
  const SWATCH = { gold: "#ffd479", ice: "#8fd3ff", rose: "#ffb4c8" };
  const PALETTE = { gold: "gold", ice: "ice", rose: "ember" };

  function t() { return I18N[state.lang] || I18N.zh; }

  function getUserId() {
    let id = localStorage.getItem("o4_user_id");
    if (!id) {
      id = "web_" + Date.now().toString(36) + "_" + Math.random().toString(36).slice(2, 8);
      localStorage.setItem("o4_user_id", id);
    }
    return id;
  }

  function loadAlbum() {
    try {
      const raw = JSON.parse(localStorage.getItem("o4_album") || "null");
      if (raw && Array.isArray(raw.sigils)) return { sigils: raw.sigils.slice(-12), streak: raw.streak || 1, day: raw.day || "" };
    } catch (e) { /* ignore */ }
    return { sigils: [], streak: 1, day: "" };
  }
  function saveAlbum() {
    try { localStorage.setItem("o4_album", JSON.stringify(state.album)); } catch (e) { /* ignore */ }
  }
  function today() {
    const d = new Date();
    return d.getFullYear() + "-" + (d.getMonth() + 1) + "-" + d.getDate();
  }
  function recordSigil() {
    const key = state.wish + "|" + state.color + "|" + state.symbol;
    if (state.album.sigils.indexOf(key) < 0) state.album.sigils.push(key);
    if (state.album.day !== today()) {
      state.album.streak = state.album.day ? state.album.streak + 1 : 1;
      state.album.day = today();
    }
    saveAlbum();
  }
  function todaySigils() {
    return state.album.day === today() ? state.album.sigils : state.album.sigils.slice(-3);
  }

  function api(path, options) {
    return fetch(path, options).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (body) {
        if (!res.ok) {
          const err = new Error(body.message || ("HTTP " + res.status));
          err.status = res.status;
          throw err;
        }
        return body;
      });
    });
  }

  function localeKey() {
    if (!state.activity) return state.lang === "en" ? "en" : "zh-CN";
    const locales = state.activity.locales || [];
    const want = state.lang === "en" ? ["en", "en-GB", "en-US"] : ["zh-CN", "zh"];
    for (const w of want) if (locales.indexOf(w) >= 0) return w;
    return state.activity.default_locale || locales[0] || "zh-CN";
  }

  function prizeName(tier) {
    const key = localeKey();
    const i18n = tier.i18n || {};
    if (i18n[key] && i18n[key].name) return i18n[key].name;
    for (const k in i18n) if (i18n[k] && i18n[k].name) return i18n[k].name;
    const r = tier.reward || {};
    if (r.type === "coupon") return (state.lang === "en" ? r.currency + " " + r.value + " coupon" : r.value + " " + r.currency + " 券");
    if (r.type === "free_shipping") return state.lang === "en" ? "Free shipping" : "免邮";
    if (r.type === "points") return (state.lang === "en" ? r.value + " points" : r.value + " 积分");
    if (r.type === "product") return state.lang === "en" ? "Item at " + r.value : r.value + " 元购";
    return state.lang === "en" ? "Gift" : "小礼品";
  }

  /* ---------- seg controls ---------- */
  function layoutSeg(seg) {
    const thumb = seg.querySelector(".seg-thumb");
    const active = seg.querySelector('[aria-checked="true"]');
    if (!thumb || !active) return;
    thumb.style.width = active.offsetWidth + "px";
    thumb.style.transform = "translateX(" + (active.offsetLeft - 5) + "px)";
  }
  function layoutAllSegs() { document.querySelectorAll(".seg").forEach(layoutSeg); }

  function bindSegs() {
    document.querySelectorAll(".seg").forEach(function (seg) {
      const group = seg.dataset.group;
      seg.querySelectorAll(".seg-item").forEach(function (item) {
        item.addEventListener("click", function () {
          seg.querySelectorAll(".seg-item").forEach(function (x) { x.setAttribute("aria-checked", "false"); });
          item.setAttribute("aria-checked", "true");
          state[group] = item.dataset.value;
          if (group === "wish") localStorage.setItem("o4_wish", state.wish);
          if (group === "color") localStorage.setItem("o4_color", state.color);
          if (group === "symbol") localStorage.setItem("o4_symbol", state.symbol);
          layoutSeg(seg);
          renderSigil(true);
          if (group === "color") applyPalette();
        });
      });
    });
  }

  function applyPalette() {
    if (window.__starwishPalette) window.__starwishPalette(PALETTE[state.color] || "gold");
  }

  /* ---------- render ---------- */
  function renderSigil(flash) {
    const tr = t();
    const wish = tr.wishes[state.wish], color = tr.colors[state.color], symbol = tr.symbols[state.symbol];
    const line = $("sigilLine");
    if (line) {
      line.innerHTML = tr.sigil + " <strong>" + wish + " · " + color + " · " + symbol + "</strong>";
      if (flash) {
        const strong = line.querySelector("strong");
        if (strong) { strong.classList.remove("flash"); void strong.offsetWidth; strong.classList.add("flash"); }
      }
    }
    const dock = $("dockSigil");
    if (dock) dock.innerHTML = tr.sigil + " · <b>" + wish + " · " + color + " · " + symbol + "</b>";
  }

  function renderChance() {
    const tr = t();
    const status = state.activity ? state.activity.status : "open";
    const left = state.chance;
    const pill = $("chanceText");
    if (pill) {
      pill.textContent = status !== "open" ? tr.status[status] : left == null ? tr.chance(0).replace(/\d+/, "…") : tr.chance(left);
    }
    const btn = $("drawBtn"), label = $("drawLabel");
    if (!btn || !label) return;
    const closed = status !== "open";
    btn.disabled = state.busy || closed || (left != null && left <= 0);
    label.textContent = closed ? tr.drawClosed : (left != null && left <= 0 ? tr.drawDone : tr.draw);
  }

  function renderPrizes() {
    const tr = t();
    const a = state.activity;
    $("prizesTitle").textContent = tr.prizes;
    $("noPrizeLabel").textContent = tr.noPrize;
    const tiers = (a && a.tiers) || [];
    const sum = tiers.reduce(function (s, x) { return s + (Number(x.probability) || 0); }, 0);
    $("noPrizeOdds").textContent = Math.round(Math.max(0, 1 - sum) * 100) + "%";
    $("prizeList").innerHTML = tiers.map(function (tier) {
      const pct = Math.round((Number(tier.probability) || 0) * 1000) / 10;
      const left = tier.stock_left == null ? tier.stock_total : tier.stock_left;
      return '<div class="prize-row">' +
        '<span class="prize-dot" style="background:' + (tier.display && tier.display.color || "#ffd479") + ';color:' + (tier.display && tier.display.color || "#ffd479") + '"></span>' +
        '<div><p class="prize-name">' + prizeName(tier) + '</p><p class="prize-sub">' + tr.left(left) + '</p></div>' +
        '<div class="prize-right"><b class="prize-odds mono-num">' + pct + '%</b></div></div>';
    }).join("");
  }

  function renderAlbum() {
    const tr = t();
    const uniq = Array.from(new Set(todaySigils()));
    $("albumTitle").textContent = tr.album;
    $("albumCount").textContent = Math.min(3, uniq.length) + "/3";
    $("albumNote").textContent = tr.albumNote;
    $("streakText").textContent = tr.streak(state.album.streak);
    $("albumSlots").innerHTML = [0, 1, 2].map(function (i) {
      const sym = uniq[i] ? uniq[i].split("|")[2] : null;
      return '<div class="slot ' + (sym ? "filled" : "") + '">' + (sym ? GLYPH[sym] : "·") + "</div>";
    }).join("");
  }

  function renderCalendar() {
    const tr = t();
    $("calTitle").textContent = tr.cal;
    $("calNote").textContent = tr.calNote;
    const a = state.activity;
    const days = [];
    if (a && a.time_window) {
      const start = new Date(a.time_window.start), end = new Date(a.time_window.end);
      const n = Math.min(6, Math.max(1, Math.round((end - start) / 86400000) + 1));
      for (let i = 0; i < n; i++) {
        const d = new Date(start.getTime() + i * 86400000);
        days.push({ label: (d.getMonth() + 1) + "/" + d.getDate(), today: d.toDateString() === new Date().toDateString(), past: d < new Date() && d.toDateString() !== new Date().toDateString() });
      }
    }
    $("calRange").textContent = days.length ? days[0].label + "–" + days[days.length - 1].label : "";
    $("cal").innerHTML = days.map(function (d) {
      const cls = d.today ? "today" : d.past ? "done" : "";
      return '<div class="cal-node ' + cls + '"><span class="cal-ring">' + (d.today ? "★" : d.past ? "✦" : "·") + '</span><span>' + d.label + "</span></div>";
    }).join("");
  }

  function renderNav() {
    const tr = t();
    const a = state.activity;
    const copy = (a && a.copy && a.copy[localeKey()]) || {};
    $("brand").textContent = tr.brand;
    $("langBtn").textContent = tr.lang;
    $("adminBtn").textContent = tr.admin;
    $("eyebrow").textContent = tr.eyebrow;
    $("title").textContent = copy.title || tr.title;
    $("subtitle").textContent = copy.subtitle || tr.subtitle;
    $("statusText").textContent = tr.status[a ? a.status : "open"] || tr.status.open;
    $("panelKicker").textContent = tr.panelKicker;
    $("comboBadge").textContent = tr.combo;
    $("labelWish").textContent = tr.lWish;
    $("labelColor").textContent = tr.lColor;
    $("labelSymbol").textContent = tr.lSymbol;
    $("fairNote").textContent = tr.fair;
    $("rulesBtn").textContent = tr.rules;
    $("foot").textContent = tr.foot;

    const tiers = (a && a.tiers) || [];
    if (tiers.length) {
      const lim = a.limits || {};
      const freq = lim.reset_period === "daily"
        ? (state.lang === "en" ? `${lim.per_user_draws} wishes daily` : `每天 ${lim.per_user_draws} 次机会`)
        : (state.lang === "en" ? `${lim.per_user_draws} wishes in total` : `整场 ${lim.per_user_draws} 次机会`);
      $("heroPrize").textContent = tr.heroPrize(prizeName(tiers[0]), freq);
    }

    document.querySelectorAll(".seg").forEach(function (seg) {
      const g = seg.dataset.group;
      seg.querySelectorAll(".seg-item").forEach(function (item) {
        const v = item.dataset.value;
        if (g === "wish") item.innerHTML = '<span class="sym">' + WISH_GLYPH[v] + "</span>" + (tr.wishes[v] || v);
        else if (g === "color") item.innerHTML = '<i class="sw" style="background:' + SWATCH[v] + ";color:" + SWATCH[v] + '"></i>' + (tr.colors[v] || v);
        else item.innerHTML = '<i class="sym">' + GLYPH[v] + "</i>" + (tr.symbols[v] || v);
        item.setAttribute("aria-checked", v === state[g] ? "true" : "false");
      });
    });
  }

  function renderAll() {
    renderNav();
    renderChance();
    renderPrizes();
    renderAlbum();
    renderCalendar();
    renderSigil(false);
    requestAnimationFrame(layoutAllSegs);
  }

  /* ---------- draw ---------- */
  function fireBurst() {
    var frame = document.getElementById("frame");
    var btn = document.getElementById("drawBtn");
    if (!frame || !btn) return;
    var fr = frame.getBoundingClientRect();
    var br = btn.getBoundingClientRect();
    var ox = br.left - fr.left + br.width / 2;
    var oy = br.top - fr.top + br.height / 2;
    if (fx) {
      fx.burst(ox, oy);
      setTimeout(function () { fx.burst(ox - 74, oy - 46, { scale: 0.36, rings: false }); }, 110);
      setTimeout(function () { fx.burst(ox + 78, oy - 34, { scale: 0.3, rings: false }); }, 210);
    } else {
      burst();
    }
    frame.classList.add("fx-shake");
    btn.classList.add("fx-charge");
    setTimeout(function () { frame.classList.remove("fx-shake"); }, 380);
    setTimeout(function () { btn.classList.remove("fx-charge"); }, 520);
  }

  function burst() {
    const btn = $("drawBtn");
    const r = btn.getBoundingClientRect();
    for (let i = 0; i < 14; i++) {
      const s = document.createElement("span");
      s.style.cssText = "position:fixed;left:" + (r.left + r.width / 2) + "px;top:" + (r.top + r.height / 2) + "px;width:5px;height:5px;border-radius:50%;pointer-events:none;z-index:60;background:" + (i % 3 === 0 ? "#8fd3ff" : i % 3 === 1 ? "#ffd479" : "#fff") + ";box-shadow:0 0 12px currentColor;transition:transform .9s cubic-bezier(.16,1,.3,1),opacity .9s ease";
      document.body.appendChild(s);
      const a = (Math.PI * 2 * i) / 14, d = 60 + Math.random() * 90;
      requestAnimationFrame(function () { s.style.transform = "translate(" + Math.cos(a) * d + "px," + Math.sin(a) * d + "px) scale(.4)"; s.style.opacity = "0"; });
      setTimeout(function () { s.remove(); }, 1000);
    }
  }

  function draw() {
    if (state.busy) return;
    if (state.chance != null && state.chance <= 0) return;
    state.busy = true;
    renderChance();
    fireBurst();
    if (window.__starflow) {
      try { window.__starflow.setConfig({ flowSpeed: 3.6, bloomIntensity: 1.38, intensity: 1.6 }); } catch (e) {}
      setTimeout(function () {
        try { window.__starflow.setConfig({ flowSpeed: 0.5, bloomIntensity: 0.9, intensity: 1.32 }); } catch (e) {}
      }, 640);
    }

    var payload = null, failure = null;
    api("/api/draw", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: state.userId })
    }).then(function (data) {
      payload = data;
    }).catch(function (err) {
      failure = err;
    }).then(function () {
      // let the burst play before the card lands
      setTimeout(function () {
        if (payload) {
          state.chance = payload.remaining_chances;
          var tier = (state.activity.tiers || []).find(function (x) { return x.prize_id === payload.prize_id; });
          state.last = tier || null;
          recordSigil();
          renderAlbum();
          renderResult(tier);
          refreshActivity(true);
        } else if (failure && failure.status === 429) {
          state.chance = 0;
          renderResult(null, "no_chances");
        } else if (failure && failure.status === 403) {
          renderResult(null, "closed");
        } else {
          renderResult(null, "network");
        }
        state.busy = false;
        renderChance();
        if (!payload) { refreshMe(true); refreshActivity(true); }
      }, location.search.indexOf("fx=hold") >= 0 ? 8000 : 900);
    });
  }

  function renderResult(tier, kind) {
    const tr = t();
    const box = $("result");
    const sigil = GLYPH[state.symbol] + " " + tr.wishes[state.wish] + " · " + tr.colors[state.color] + " · " + tr.symbols[state.symbol];
    box.classList.remove("hidden");
    let html = "";
    if (kind === "network") {
      html = '<p class="rk">' + tr.miss + "</p><p class=\"rsig\">" + sigil + "</p><h3>" + tr.errNet + "</h3>" +
        '<div class="result-actions"><button class="btn-primary" id="retryBtn">' + tr.errRetry + "</button></div>";
    } else if (kind === "closed") {
      html = '<p class="rk">' + tr.drawClosed + "</p><h3>" + tr.drawClosed + "</h3>";
    } else if (kind === "no_chances" || (state.chance === 0 && !tier)) {
      html = '<p class="rk">' + tr.drawDone + "</p><h3>" + tr.drawDone + "</h3>" +
        '<p class="body">' + tr.noChanceBody((state.activity && state.activity.limits && state.activity.limits.per_user_draws) || 3) + "</p>";
    } else if (tier) {
      const name = prizeName(tier);
      const rw = tier.reward || {};
      const value = rw.currency ? rw.value + " " + rw.currency : String(rw.value);
      html = '<p class="rk">' + tr.win + "</p><p class=\"rsig\">" + sigil + "</p><h3>" + name + "</h3>" +
        '<p class="body">' + tr.winBody(name, value, tr.usage[rw.type] || "") + "</p>" +
        '<div class="result-actions"><button class="btn-primary" id="againBtn">' + tr.again + "</button>" +
        '<button class="btn-ghost" id="rulesBtn2">' + tr.viewRules + "</button></div>";
    } else {
      const allSold = (state.activity.tiers || []).length > 0 && (state.activity.tiers || []).every(function (x) { return x.stock_left != null && x.stock_left <= 0; });
      html = allSold
        ? '<p class="rk">' + tr.soldout + "</p><h3>" + tr.soldout + "</h3><p class=\"body\">" + tr.soldoutBody + "</p>"
        : '<p class="rk">' + tr.miss + "</p><p class=\"rsig\">" + sigil + "</p><h3>" + tr.miss + "</h3><p class=\"body\">" + tr.missBody + "</p>" +
          '<div class="result-actions"><button class="btn-primary" id="againBtn">' + tr.again + "</button>" +
          '<button class="btn-ghost" id="rulesBtn2">' + tr.viewRules + "</button></div>";
    }
    box.innerHTML = html;
    const again = $("againBtn");
    if (again) again.onclick = function () { box.classList.add("hidden"); draw(); };
    const retry = $("retryBtn");
    if (retry) retry.onclick = function () { box.classList.add("hidden"); draw(); };
    const rules = $("rulesBtn2");
    if (rules) rules.onclick = showRules;
  }

  /* ---------- data ---------- */
  function refreshActivity(silent) {
    return api("/api/activity").then(function (a) {
      state.activity = a;
      renderAll();
      return a;
    }).catch(function () { if (!silent) toast("活动信息读取失败"); });
  }
  function refreshMe(silent) {
    return api("/api/me?user_id=" + encodeURIComponent(state.userId)).then(function (me) {
      state.chance = me.remaining_chances;
      renderChance();
      return me;
    }).catch(function () { if (!silent) toast("暂时读不到剩余次数"); });
  }

  function showRules() {
    const tr = t();
    const a = state.activity;
    if (!a) return;
    const lim = a.limits || {};
    const lines = (a.tiers || []).map(function (tier) {
      return '<div class="rule-line"><span>' + prizeName(tier) + "</span><span>" + Math.round(tier.probability * 1000) / 10 + "% · " + ((tier.stock_left == null ? tier.stock_total : tier.stock_left)) + "</span></div>";
    }).join("");
    alert((state.lang === "en" ? "Odds & stock\n" : "概率与库存\n") + lines.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim() +
      "\n" + (state.lang === "en" ? "Daily chances: " : "每日次数：") + lim.per_user_draws);
  }

  function enterGame() {
    if (document.body.classList.contains("entered")) return;
    if (window.__starwishEnter) window.__starwishEnter();
    document.body.classList.remove("intro-mode");
    document.body.classList.add("entered");
    var el = document.getElementById("intro");
    if (el) {
      el.classList.add("gone");
      setTimeout(function () { if (el.parentNode) el.parentNode.removeChild(el); }, 900);
    }
  }

  function toast(msg) {
    const tr = t();
    const el = document.createElement("div");
    el.textContent = msg;
    el.style.cssText = "position:fixed;left:50%;bottom:96px;transform:translateX(-50%);z-index:80;background:rgba(16,26,58,.96);border:1px solid rgba(255,255,255,.14);border-radius:999px;padding:10px 18px;font-size:13px;color:#f4f7ff;box-shadow:0 20px 50px rgba(0,0,0,.5)";
    document.body.appendChild(el);
    setTimeout(function () { el.remove(); }, 3200);
  }

  /* ---------- boot ---------- */
  function boot() {
    if (state.lang !== "en") state.lang = "zh";
    renderAll();
    bindSegs();
    if (window.__createStarFX) fx = window.__createStarFX(document.getElementById("frame"));

    // hover: follow glow + slight parallax tilt on the sky canvas
    (function bindHover() {
      var frame = document.getElementById("frame");
      var sky = document.getElementById("sky");
      if (!frame || !sky) return;
      var glow = document.createElement("div");
      glow.className = "hover-glow";
      frame.appendChild(glow);
      var raf = 0, gx = 0, gy = 0;
      frame.addEventListener("pointermove", function (e) {
        var r = frame.getBoundingClientRect();
        gx = e.clientX - r.left;
        gy = e.clientY - r.top;
        if (raf) return;
        raf = requestAnimationFrame(function () {
          raf = 0;
          glow.style.opacity = "1";
          glow.style.transform = "translate(" + gx + "px," + gy + "px) translate(-50%,-50%)";
          var nx = gx / r.width - 0.5;
          var ny = gy / r.height - 0.5;
          sky.style.transform = "perspective(900px) rotateY(" + (nx * 2.2).toFixed(2) +
            "deg) rotateX(" + (-ny * 2.2).toFixed(2) + "deg) scale(1.02)";
        });
      }, { passive: true });
      frame.addEventListener("pointerleave", function () {
        glow.style.opacity = "0";
        sky.style.transform = "none";
      });

      var hint = document.getElementById("frameHint");
      if (hint) {
        var hide = function () { hint.classList.add("gone"); };
        setTimeout(hide, 12000);
        frame.addEventListener("pointerdown", hide, { once: true });
      }
    })();
    $("drawBtn").addEventListener("click", draw);
    $("langBtn").addEventListener("click", function () {
      state.lang = state.lang === "zh" ? "en" : "zh";
      localStorage.setItem("o4_lang", state.lang);
      renderAll();
      if (state.result) renderResult(state.last);
    });
    $("adminBtn").addEventListener("click", function () { window.location.href = "/admin"; });

    var startBtn = document.getElementById("startBtn");
    if (startBtn) startBtn.addEventListener("click", enterGame);
    if (location.search.indexOf("skip=1") >= 0) setTimeout(enterGame, 60);
    $("rulesBtn").addEventListener("click", showRules);
    window.addEventListener("resize", function () { requestAnimationFrame(layoutAllSegs); });


    refreshActivity(false).then(function () { return refreshMe(false); }).then(function () {
      if (state.chance === 0) renderResult(null, "no_chances");
    });
    setInterval(function () { refreshActivity(true); refreshMe(true); }, 20000);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
