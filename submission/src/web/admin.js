(function () {
  "use strict";

  const EXAMPLES = {
    gen: [
      ["G01 中东转盘", "给中东与北非站做一个年末大促幸运转盘，四档奖品从高到低依次是：50 美元券、15 美元券、免邮、100 积分，每人整场 3 次机会，最多中 1 次，活动 11 月 20 日至 12 月 5 日，阿拉伯语和英语。"],
      ["G07 新加坡测试", "新加坡站会员日做一个导购测试，答完 5 道穿搭题后抽一次奖，分享结果额外再抽 1 次，奖品分两档从高到低：30 新加坡元券 200 张、免邮 1000 张，每人整场限 1 次基础参与机会，不限中奖次数，活动 12 月 8 日至 12 月 10 日，英语。"],
      ["G03 美国刮刮卡", "给美国站做一个黑五刮刮卡，奖品分三档：50 美元券 100 张、10 美元券 500 张、免邮券 2000 张，每人每天刮 2 次，每人最多中 1 次，活动从 11 月 27 日零点到 11 月 30 日结束，纽约时间。"],
      ["X01 概率超限", "德国站双 12 做转盘，头奖中奖率 60%、二等奖 30%、三等奖 20%，每人 3 次机会，活动 12 月 10 日到 12 月 12 日。"]
    ],
    mod: [
      ["M01 头奖 +30", "G01 的中东转盘头奖库存再追加 30 份，其他不变。"],
      ["M02 次数 1→2", "G07 新加坡导购测试正在进行中，现在把每人基础参与机会从 1 次改为 2 次。"],
      ["M03 复用沙特站", "把 G01 的中东转盘复制一份给沙特阿拉伯站，币种换成沙特里亚尔，时间和次数保持不变，阿拉伯语和英语。"],
      ["M04 复用爱尔兰站", "把 G05 的澳大利亚转盘复制一份给爱尔兰站用于年末大促，币种换成欧元，时间从 12 月 1 日到 12 月 7 日，都柏林时间，其余配置不变。"]
    ]
  };

  const STATUS_LABELS = {
    generated: "已生成", modified: "已修改", reused: "已复用",
    blocked: "已拦截", clarification_required: "需要澄清", failed: "未完成"
  };

  const state = { summary: "", config: null, versions: [], busy: false };

  function api(path, options) {
    return fetch(path, options).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (body) {
        if (!res.ok) {
          const err = new Error(body.message || ("HTTP " + res.status));
          err.status = res.status;
          err.body = body;
          throw err;
        }
        return body;
      });
    });
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function fmtVal(v) {
    if (v === null) return "null";
    if (v === undefined) return "—";
    if (typeof v === "object") return JSON.stringify(v, null, 0);
    return String(v);
  }

  function toast(msg, ok) {
    const el = document.getElementById("toast");
    el.textContent = msg;
    el.style.borderColor = ok ? "rgba(183,247,200,.45)" : "rgba(255,138,138,.45)";
    el.classList.remove("hidden");
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { el.classList.add("hidden"); }, 3800);
  }

  function tierName(cfg, tier) {
    const i18n = tier.i18n || {};
    const zh = i18n["zh-CN"] && i18n["zh-CN"].name;
    const en = i18n.en && i18n.en.name;
    return zh || en || tier.prize_id;
  }

  function renderStats(data) {
    const stats = data.stats || {};
    const cfg = state.config || {};
    document.getElementById("statActivity").textContent = cfg.activity_id || "—";
    document.getElementById("statDraws").textContent = Number(stats.total_draws || 0).toLocaleString();
    document.getElementById("statUsers").textContent = Number(stats.unique_users || 0).toLocaleString();
    const left = (stats.tiers || []).reduce(function (s, t) { return s + Math.max(0, t.stock_total - t.issued); }, 0);
    document.getElementById("statStock").textContent = left.toLocaleString();
    document.getElementById("currentSummary").textContent = data.summary || "—";
    document.getElementById("ruleSummary").textContent = data.summary || "—";
    const tiers = (cfg.tiers || []);
    const byId = {};
    (stats.tiers || []).forEach(function (t) { byId[t.prize_id] = t; });
    document.getElementById("tiersTable").innerHTML = '<table class="data-table"><thead><tr><th>档位</th><th>概率</th><th>库存</th><th>已发</th><th>剩余</th></tr></thead><tbody>' +
      tiers.map(function (t, i) {
        const s = byId[t.prize_id] || { stock_total: t.stock_total, issued: 0 };
        return '<tr><td>' + esc(tierName(cfg, t)) + '</td><td>' + (Number(t.probability) * 100).toFixed(1) + '%</td><td>' +
          s.stock_total + '</td><td>' + s.issued + '</td><td>' + Math.max(0, s.stock_total - s.issued) + '</td></tr>';
      }).join("") + '</tbody></table>';
  }

  function renderVersions(versions) {
    const box = document.getElementById("versions");
    state.versions = versions;
    if (!versions.length) {
      box.innerHTML = '<p class="micro">还没有版本。</p>';
      return;
    }
    box.innerHTML = versions.slice().reverse().map(function (v) {
      return '<div class="version">' +
        '<div class="n">v' + v.version + '</div>' +
        '<div><div class="t">' + esc(v.label) + '</div><div class="s">' + esc(v.applied_at) + ' · ' + esc(v.activity_id) + '</div>' +
        '<div class="s">' + esc(v.summary || "") + '</div></div>' +
        '<div class="a"><button class="tiny-btn" data-rollback="' + v.version + '">回滚</button></div>' +
        '</div>';
    }).join("");
    box.querySelectorAll("[data-rollback]").forEach(function (btn) {
      btn.addEventListener("click", function () { rollback(Number(btn.getAttribute("data-rollback"))); });
    });
  }

  function refreshAll() {
    return Promise.all([
      api("/api/admin/summary"),
      api("/api/admin/versions"),
      api("/api/admin/config")
    ]).then(function (rs) {
      state.config = rs[2].config;
      renderStats(rs[0]);
      renderVersions(rs[1].versions || []);
    }).catch(function (err) {
      toast("刷新失败：" + err.message);
    });
  }

  function renderDraft(containerId, res, kind) {
    const box = document.getElementById(containerId);
    const status = res.status || "failed";
    const badgeClass = (status === "generated" || status === "modified" || status === "reused") ? "ok" :
      (status === "blocked" ? "err" : "warn");
    let html = '<div class="row" style="justify-content:space-between;align-items:flex-start">' +
      '<div><span class="badge ' + badgeClass + '">' + esc(STATUS_LABELS[status] || status) + '</span> ' +
      '<span class="micro">' + (kind === "mod" ? "修改预览" : "新活动草稿") + ' · 尚未生效</span></div>' +
      '<span class="micro">' + ((status === "blocked" || status === "clarification_required") ? "未生成可生效配置" :
        (res.validation && res.validation.passed ? "程序校验通过" : (res.validation ? "程序校验未通过" : ""))) + '</span></div>';
    if (res.summary) html += '<div class="summary-box" style="margin-top:10px">' + esc(res.summary) + '</div>';
    if (res.issues && res.issues.length) {
      html += '<div style="margin-top:10px">' + res.issues.map(function (it) {
        return '<div class="issue"><span class="path">' + esc(it.path) + '</span> · ' + esc(it.type) + '<br>' + esc(it.message) + '</div>';
      }).join("") + '</div>';
    }
    if (res.questions && res.questions.length) {
      html += '<div class="summary-box" style="margin-top:8px"><strong>需要追问：</strong><ul style="margin:6px 0 0;padding-left:18px">' +
        res.questions.map(function (q) { return '<li>' + esc(q) + '</li>'; }).join("") + '</ul></div>';
    }
    if (res.validation && res.validation.errors && res.validation.errors.length) {
      html += '<div class="issue" style="margin-top:8px;border-left-color:#ffd479;background:rgba(255,212,121,.07)"><strong>校验拦截：</strong><br>' +
        res.validation.errors.map(esc).join("<br>") + '</div>';
    }
    if (res.config) {
      const assumptions = res.config.assumptions || [];
      if (assumptions.length) {
        html += '<h3 style="font-size:13px;margin:16px 0 4px">系统补全声明（' + assumptions.length + '）</h3><div class="assumptions">' +
          assumptions.map(function (a) {
            return '<div class="assumption"><div class="p">' + esc(a.path) + '</div><div class="v">= ' +
              esc(a.value) + '</div><div class="r">' + esc(a.reason) + '</div></div>';
          }).join("") + '</div>';
      }
      const changes = res.changes || res.diff || [];
      if (changes.length) {
        html += '<h3 style="font-size:13px;margin:16px 0 4px">逐字段差异（' + changes.length + '）</h3>' +
          '<table class="diff-table"><thead><tr><th>路径</th><th>修改前</th><th>修改后</th></tr></thead><tbody>' +
          changes.map(function (c) {
            return '<tr><td class="mono">' + esc(c.path) + '</td><td class="mono">' + esc(fmtVal(c.before)) +
              '</td><td class="mono">' + esc(fmtVal(c.after)) + '</td></tr>';
          }).join("") + '</tbody></table>';
      }
      html += '<div class="row" style="margin-top:14px">' +
        (kind === "mod"
          ? '<button class="primary-btn" data-apply="preserve">确认并生效（保留已发放数据）</button>' +
            '<button class="secondary-btn" data-apply="new">作为新活动生效</button>'
          : '<button class="primary-btn" data-apply="new">确认并生效（新活动）</button>') +
        '</div>';
      html += '<details style="margin-top:10px"><summary class="micro">查看 checker 最小配置</summary><pre class="json">' +
        esc(JSON.stringify(res.min_config || {}, null, 2)) + '</pre></details>';
      html += '<details style="margin-top:6px"><summary class="micro">查看完整配置 JSON</summary><pre class="json">' +
        esc(JSON.stringify(res.config, null, 2)) + '</pre></details>';
    }
    box.innerHTML = html;
    box.querySelectorAll("[data-apply]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const preserve = btn.getAttribute("data-apply") === "preserve";
        apply(res.config, preserve, kind === "mod" ? "一句话修改（保留数据）" : "一句话生成");
        btn.disabled = true;
      });
    });
  }

  function apply(cfg, preserve, label) {
    if (!cfg) return;
    api("/api/admin/apply", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ config: cfg, preserve_data: preserve, label: label })
    }).then(function () {
      toast(preserve ? "已按进行中修改生效，已发放与用户数据已保留。" : "已作为新活动生效。", true);
      return refreshAll();
    }).catch(function (err) {
      toast("生效失败：" + err.message);
    });
  }

  function generate() {
    const prompt = document.getElementById("genPrompt").value.trim();
    if (!prompt) { toast("请先输入一句需求。"); return; }
    api("/api/admin/generate", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt: prompt })
    }).then(function (res) {
      renderDraft("genResult", res, "gen");
      toast("草稿已生成，确认前不会生效。", true);
    }).catch(function (err) { toast("生成失败：" + err.message); });
  }

  function modify() {
    const prompt = document.getElementById("modPrompt").value.trim();
    if (!prompt) { toast("请先输入一句修改或复用需求。"); return; }
    api("/api/admin/modify", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt: prompt })
    }).then(function (res) {
      renderDraft("modResult", res, "mod");
      toast("修改预览已生成，确认前不会生效。", true);
    }).catch(function (err) { toast("修改失败：" + err.message); });
  }

  function rollback(version) {
    api("/api/admin/rollback", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ version: version })
    }).then(function () {
      toast("已回滚到版本 " + version + "，数据已保留。", true);
      return refreshAll();
    }).catch(function (err) { toast("回滚失败：" + err.message); });
  }

  function exportMin() {
    api("/api/admin/export").then(function (res) {
      document.getElementById("exportBox").classList.remove("hidden");
      document.getElementById("exportJson").textContent = JSON.stringify(res.min_config, null, 2);
      toast("已导出 checker 最小配置。", true);
    }).catch(function (err) { toast("导出失败：" + err.message); });
  }

  function buildChips() {
    const gen = document.getElementById("genChips");
    const mod = document.getElementById("modChips");
    EXAMPLES.gen.forEach(function (pair) {
      const b = document.createElement("button");
      b.className = "chip"; b.textContent = pair[0];
      b.addEventListener("click", function () { document.getElementById("genPrompt").value = pair[1]; });
      gen.appendChild(b);
    });
    EXAMPLES.mod.forEach(function (pair) {
      const b = document.createElement("button");
      b.className = "chip"; b.textContent = pair[0];
      b.addEventListener("click", function () { document.getElementById("modPrompt").value = pair[1]; });
      mod.appendChild(b);
    });
  }

  function bind() {
    document.getElementById("genBtn").addEventListener("click", generate);
    document.getElementById("modBtn").addEventListener("click", modify);
    document.getElementById("genClearBtn").addEventListener("click", function () {
      document.getElementById("genPrompt").value = "";
      document.getElementById("genResult").innerHTML = "";
    });
    document.getElementById("modClearBtn").addEventListener("click", function () {
      document.getElementById("modPrompt").value = "";
      document.getElementById("modResult").innerHTML = "";
    });
    document.getElementById("exportBtn").addEventListener("click", exportMin);
    document.getElementById("refreshBtn").addEventListener("click", refreshAll);
    buildChips();
    refreshAll();
    setInterval(function () { refreshAll().catch(function () {}); }, 8000);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bind);
  } else {
    bind();
  }
})();
