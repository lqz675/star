#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
O4 · 一键小游戏 —— 可靠性门槛压测器 checker.py（主办方统一版本）

对选手服务的统一最小接口做高并发压测，检查：
  a) 零超发：每个奖品档位 已发放 <= 库存；
  b) 统计一致：响应中的中奖计数 / 参与次数 / 参与人数 与 GET /api/stats 一致；
  c) 单用户上限：每个用户成功参与次数 <= per_user_draws、中奖次数 <= per_user_wins，且上限内不误拒；
  d) 概率偏差：库存充足时（>= 20,000 次），各档实际中奖比例与配置概率偏差 <= 1 个百分点，
     期望中奖 >= 30 次的档位不能一次都不中；
  e) 结果未知：库存场景中结果未知的请求不超过 5%；
  f) 错误率与延迟（P50/P95/P99，仅报告）；
  g) --strict 模式：概率场景 >= 100,000 次有效抽奖，偏差 <= 0.5 个百分点（仅报告，不影响门槛）；
  h) 库存发完（库存场景各档已发放 = 库存；仅报告，--audit 时为门槛）、库存耗尽后不回落（仅报告），
     并按《验收项目与评分细则》给出 ENG-01/02/05 参考分。
输出人类可读摘要 + JSON 报告（默认 checker_report.json）。退出码：0 = 通过；1 = 未通过；2 = 无法运行（连不上/参数错误）。

只依赖 Python 3.9+ 标准库。用法见《执行与评分协议》，常用：
  python checker.py --base-url http://127.0.0.1:8000 --config activity_config.example.json --team 你的队名
  python checker.py --base-url ... --config ... --strict                        # 额外报告严格概率（10 万次抽奖）
  python checker.py --base-url ... --audit                                      # 审查模式：用内置官方配置复跑
  python checker.py --base-url ... --config ... --no-reset --scenario stock      # 服务未实现 /api/reset 时，分场景跑
  python checker.py --config ... --dump-configs out_dir/                        # 导出 checker 使用的场景配置
"""
import argparse
import hashlib
import http.client
import json
import os
import platform
import random
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

CHECKER_VERSION = "O4-checker-1.3"
PROB_TOL = 0.01            # 概率偏差阈值：±1 个百分点
PROB_MIN_DRAWS = 20000     # 概率检查最少有效抽奖次数
STRICT_TOL = 0.005         # 严格概率阈值：±0.5 个百分点（仅报告）
STRICT_MIN_DRAWS = 100000  # 严格概率最少有效抽奖次数
OFFICIAL = {"stock_users": 400, "threads": 64, "prob_draws": 20000}
AMB_MAX = 0.05             # 库存场景结果未知比例上限：5%
ZERO_WIN_MIN_EXPECTED = 30 # 期望中奖数 >= 30 的档位一次都没中出，概率检查不通过
FALLBACK = {"users": 40, "draws": 50, "min_ok": 1000, "p_top": 0.5, "p_next": 0.3, "tol": 0.10}  # 不回落检查
# 审查模式（--audit）使用的官方配置，内容与 03_样例数据/activity_config.min.json 逐字节相同
OFFICIAL_MIN_CONFIG = """{
  "activity_id": "mena_yearend_wheel_2026",
  "per_user_draws": 3,
  "per_user_wins": 1,
  "time_window": {
    "start": "2026-11-20T00:00:00+03:00",
    "end": "2026-12-05T23:59:59+03:00"
  },
  "tiers": [
    {
      "prize_id": "T1_COUPON_50",
      "probability": 0.01,
      "stock_total": 20
    },
    {
      "prize_id": "T2_COUPON_15",
      "probability": 0.05,
      "stock_total": 150
    },
    {
      "prize_id": "T3_FREESHIP",
      "probability": 0.2,
      "stock_total": 800
    },
    {
      "prize_id": "T4_POINTS_100",
      "probability": 0.3,
      "stock_total": 3000
    }
  ]
}
"""


# ----------------------------------------------------------------------------- 配置
def load_min_config(path):
    """从活动配置中提取 checker 需要的最小字段。兼容完整示例配置（activity_config.example.json）与最小格式。"""
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    return parse_min_config(cfg)


def parse_min_config(cfg):
    lim = cfg.get("limits") or {}
    pud = cfg.get("per_user_draws", lim.get("per_user_draws"))
    puw = cfg.get("per_user_wins", lim.get("per_user_wins"))
    tiers = []
    for t in cfg.get("tiers") or []:
        tiers.append({"prize_id": str(t["prize_id"]), "probability": float(t["probability"]),
                      "stock_total": int(t["stock_total"])})
    errs = []
    if not isinstance(pud, int) or pud < 1:
        errs.append("per_user_draws（或 limits.per_user_draws）必须是 >= 1 的整数")
    if puw is not None and (not isinstance(puw, int) or puw < 0):
        errs.append("per_user_wins 必须是 >= 0 的整数或 null（不限）")
    if not tiers:
        errs.append("tiers 不能为空")
    ids = [t["prize_id"] for t in tiers]
    if len(set(ids)) != len(ids):
        errs.append("prize_id 必须唯一")
    ps = sum(t["probability"] for t in tiers)
    if any(t["probability"] < 0 for t in tiers) or ps > 1 + 1e-9:
        errs.append("各档 probability 需 >= 0 且总和 <= 1（剩余部分为未中奖），当前总和 %.4f" % ps)
    if any(t["stock_total"] < 0 for t in tiers):
        errs.append("stock_total 必须 >= 0")
    if errs:
        raise SystemExit("配置文件不合法：\n  - " + "\n  - ".join(errs))
    return {"activity_id": str(cfg.get("activity_id", "unnamed")), "per_user_draws": pud,
            "per_user_wins": puw, "tiers": tiers}


def iso(dt):
    return dt.replace(microsecond=0).isoformat()


def build_scenarios(base, a, fixed_window):
    """由基础配置派生两个压测场景的“最小配置”（checker 通过 /api/reset 下发，或 --dump-configs 导出）。"""
    if fixed_window:
        window = {"start": "2000-01-01T00:00:00+00:00", "end": "2099-12-31T23:59:59+00:00"}
    else:
        now = datetime.now(timezone.utc)
        window = {"start": iso(now - timedelta(hours=1)), "end": iso(now + timedelta(hours=6))}
    out = {}
    # 场景 A：库存紧张 + 同一用户并发连点 → 考零超发、次数上限、统计一致
    lim = base["per_user_draws"]
    dpu = a.stock_draws_per_user if a.stock_draws_per_user else lim + 2
    tot = a.stock_users * min(dpu, lim)
    tiers = []
    for t in base["tiers"]:
        s = max(1, int(t["probability"] * tot * 0.3)) if t["probability"] > 0 else 0
        if t["stock_total"] > 0:
            s = min(s, t["stock_total"])
        tiers.append({"prize_id": t["prize_id"], "probability": t["probability"], "stock_total": s})
    out["stock"] = {
        "config": {"activity_id": base["activity_id"] + "__chk_stock", "per_user_draws": lim,
                   "per_user_wins": base["per_user_wins"], "time_window": window, "tiers": tiers},
        "users": a.stock_users, "draws_per_user": dpu, "order": "burst",
    }
    # 场景 B：库存充足 + 大量抽奖 → 考概率偏差（不设中奖上限，避免干扰概率）
    plim = a.prob_draws_per_user
    ptot = a.prob_users * plim
    out["prob"] = {
        "config": {"activity_id": base["activity_id"] + "__chk_prob", "per_user_draws": plim,
                   "per_user_wins": None, "time_window": window,
                   "tiers": [{"prize_id": t["prize_id"], "probability": t["probability"],
                              "stock_total": ptot * 2 + 1000} for t in base["tiers"]]},
        "users": a.prob_users, "draws_per_user": plim + 1, "order": "shuffle",
    }
    return out


# ----------------------------------------------------------------------------- HTTP
class Client(object):
    def __init__(self, base_url, timeout, token=None):
        u = urlsplit(base_url)
        if u.scheme not in ("http", "https"):
            raise SystemExit("--base-url 必须以 http:// 或 https:// 开头")
        self.https = u.scheme == "https"
        self.host = u.hostname
        self.port = u.port or (443 if self.https else 80)
        self.prefix = u.path.rstrip("/")
        self.timeout = timeout
        self.token = token

    def conn(self):
        cls = http.client.HTTPSConnection if self.https else http.client.HTTPConnection
        return cls(self.host, self.port, timeout=self.timeout)

    def request(self, conn, method, path, obj=None, raw=None):
        body = raw if raw is not None else (json.dumps(obj).encode("utf-8") if obj is not None else None)
        headers = {"Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if self.token and path.endswith("/api/reset"):
            headers["X-Reset-Token"] = self.token
        conn.request(method, self.prefix + path, body=body, headers=headers)
        r = conn.getresponse()
        data = r.read()
        return r.status, data

    def once(self, method, path, obj=None, raw=None):
        c = self.conn()
        try:
            return self.request(c, method, path, obj, raw)
        finally:
            c.close()


def parse_json(data):
    try:
        return json.loads(data.decode("utf-8"))
    except Exception:
        return None


def get_stats(cli):
    st, data = cli.once("GET", "/api/stats")
    js = parse_json(data)
    if st != 200 or not isinstance(js, dict):
        return None, "GET /api/stats 返回 HTTP %s，响应：%s" % (st, data[:200])
    try:
        tiers = {}
        for t in js["tiers"]:
            tiers[str(t["prize_id"])] = {"stock_total": int(t["stock_total"]), "issued": int(t["issued"])}
        return {"tiers": tiers, "total_draws": int(js["total_draws"]),
                "unique_users": int(js["unique_users"])}, None
    except Exception as e:
        return None, "GET /api/stats 字段不符合规范（需 tiers[].prize_id/stock_total/issued、total_draws、unique_users）：%r" % e


def pct(sorted_vals, q):
    if not sorted_vals:
        return None
    k = min(len(sorted_vals) - 1, max(0, int(round(q * (len(sorted_vals) - 1)))))
    return sorted_vals[k]


# ----------------------------------------------------------------------------- 压测
def run_load(cli, tasks, threads):
    """tasks: 按顺序排列的 user_id 列表（每个元素 = 一次 POST /api/draw）。线程同时起跑，共享任务游标。"""
    n = len(tasks)
    results = [None] * n
    cursor = [0]
    lock = threading.Lock()
    go = threading.Event()

    def worker():
        conn = cli.conn()
        go.wait()
        while True:
            with lock:
                i = cursor[0]
                cursor[0] += 1
            if i >= n:
                break
            uid = tasks[i]
            t0 = time.perf_counter()
            try:
                st, data = cli.request(conn, "POST", "/api/draw", {"user_id": uid})
                results[i] = (uid, st, data, time.perf_counter() - t0, None)
            except Exception as e:
                results[i] = (uid, None, b"", time.perf_counter() - t0, type(e).__name__)
                try:
                    conn.close()
                except Exception:
                    pass
                conn = cli.conn()
        try:
            conn.close()
        except Exception:
            pass

    ths = [threading.Thread(target=worker, daemon=True) for _ in range(threads)]
    for t in ths:
        t.start()
    t0 = time.perf_counter()
    go.set()
    for t in ths:
        t.join()
    return results, time.perf_counter() - t0


def add(checks, key, name, ok, detail, hard=True):
    checks.append({"key": key, "name": name, "pass": bool(ok), "hard": hard, "detail": detail})


def run_scenario(cli, name, sc, a, rng, seed=None):
    cfg = sc["config"]
    tier_ids = [t["prize_id"] for t in cfg["tiers"]]
    seed = a.seed if seed is None else seed
    rep = {"name": name, "config": cfg, "users": sc["users"], "draws_per_user": sc["draws_per_user"],
           "seed": seed, "checks": []}
    checks = rep["checks"]
    # ---- 重置 / 初始状态
    if not a.no_reset:
        st, data = cli.once("POST", "/api/reset", cfg)
        if st != 200:
            add(checks, "S0", "重置（POST /api/reset）", False,
                "HTTP %s：%s。若服务未实现 /api/reset，请用 --no-reset 并按《执行与评分协议》2.4 节分场景运行。" % (st, data[:200]))
            rep["pass"] = False
            return rep
    s0, err = get_stats(cli)
    if err:
        add(checks, "S0", "初始状态", False, err)
        rep["pass"] = False
        return rep
    probs = []
    if s0["total_draws"] != 0 or s0["unique_users"] != 0 or any(v["issued"] for v in s0["tiers"].values()):
        probs.append("压测前统计不为 0（total_draws=%d, unique_users=%d）" % (s0["total_draws"], s0["unique_users"]))
    for t in cfg["tiers"]:
        got = s0["tiers"].get(t["prize_id"])
        if got is None:
            probs.append("stats 缺少档位 %s" % t["prize_id"])
        elif got["stock_total"] != t["stock_total"]:
            probs.append("档位 %s stock_total=%d，场景配置为 %d" % (t["prize_id"], got["stock_total"], t["stock_total"]))
    add(checks, "S0", "初始状态与场景配置一致", not probs, "；".join(probs) or "统计为 0，档位与库存与场景配置一致")
    rep["stats_before"] = s0
    # ---- 生成任务
    tag = {"stock": "s", "prob": "p"}[name]
    users = ["chk%s%d_u%05d" % (tag, seed, i) for i in range(sc["users"])]
    if sc["order"] == "burst":
        # 同一用户的请求相邻排列：多个线程几乎同时为同一用户抽奖（模拟连点/脚本刷）
        order = users[:]
        rng.shuffle(order)
        tasks = [u for u in order for _ in range(sc["draws_per_user"])]
    else:
        tasks = [u for u in users for _ in range(sc["draws_per_user"])]
        rng.shuffle(tasks)
    results, elapsed = run_load(cli, tasks, a.threads)
    # ---- 汇总响应
    lim, wlim = cfg["per_user_draws"], cfg["per_user_wins"]
    valid = set(tier_ids)
    u_ok, u_win, u_amb, u_rej, u_rem = {}, {}, {}, {}, {}
    win = dict((p, 0) for p in tier_ids)
    codes = {}
    amb = 0
    bad = []
    lat = []
    n_ok = n_none = 0
    for uid, st, data, dt, ex in results:
        lat.append(dt)
        k = str(st) if st is not None else "transport:" + ex
        codes[k] = codes.get(k, 0) + 1
        if st == 200:
            js = parse_json(data)
            pid = js.get("prize_id", "__missing__") if isinstance(js, dict) else "__missing__"
            rem = js.get("remaining_chances") if isinstance(js, dict) else None
            if (pid is not None and pid not in valid) or not isinstance(rem, int) or isinstance(rem, bool):
                bad.append(data[:120].decode("utf-8", "replace"))
                amb += 1
                u_amb[uid] = u_amb.get(uid, 0) + 1
                continue
            n_ok += 1
            u_ok[uid] = u_ok.get(uid, 0) + 1
            u_rem.setdefault(uid, []).append(rem)
            if pid is None:
                n_none += 1
            else:
                win[pid] += 1
                u_win[uid] = u_win.get(uid, 0) + 1
        elif st is None or st >= 500:
            amb += 1          # 结果未知：服务端可能已处理
            u_amb[uid] = u_amb.get(uid, 0) + 1
        else:
            u_rej[uid] = u_rej.get(uid, 0) + 1
    lat.sort()
    rep["requests"] = {"sent": len(tasks), "ok_200": n_ok, "wins": sum(win.values()), "no_prize": n_none,
                       "status_counts": dict(sorted(codes.items())), "ambiguous": amb,
                       "malformed_200": len(bad), "malformed_examples": bad[:3]}
    rep["perf"] = {"elapsed_s": round(elapsed, 3), "rps": round(len(tasks) / elapsed, 1) if elapsed > 0 else None,
                   "latency_ms": {"p50": round(pct(lat, .5) * 1000, 2), "p95": round(pct(lat, .95) * 1000, 2),
                                  "p99": round(pct(lat, .99) * 1000, 2), "max": round(lat[-1] * 1000, 2)},
                   "error_rate": round((len(tasks) - n_ok - sum(u_rej.values())) / float(len(tasks)), 5)}
    # ---- 读取压测后统计（给服务一点时间落盘/汇总：最多重试 5 次）
    s1 = None
    for attempt in range(5):
        s1, err = get_stats(cli)
        if (s1 is not None and s1["total_draws"] >= n_ok and s1["unique_users"] >= len(u_ok) and
                all(s1["tiers"].get(p, {}).get("issued", -1) >= win[p] for p in tier_ids)):
            break
        time.sleep(0.5)
    if s1 is None:
        add(checks, "B", "统计一致", False, err)
        rep["pass"] = False
        return rep
    rep["stats_after"] = s1
    # ---- a) 零超发
    over = []
    tier_rows = []
    for t in cfg["tiers"]:
        p = t["prize_id"]
        got = s1["tiers"].get(p, {"stock_total": None, "issued": None})
        seen = max(win[p], got["issued"] if got["issued"] is not None else 0)
        if got["issued"] is None or seen > t["stock_total"]:
            over.append("%s：库存 %d，stats.issued=%s，响应中奖=%d" % (p, t["stock_total"], got["issued"], win[p]))
        tier_rows.append({"prize_id": p, "probability": t["probability"], "stock_total": t["stock_total"],
                          "issued_stats": got["issued"], "wins_in_responses": win[p]})
    rep["tiers"] = tier_rows
    add(checks, "A", "零超发（各档已发放 <= 库存）", not over, "；".join(over) or "全部档位 已发放 <= 库存")
    # ---- b) 统计一致
    inc = []
    for t in cfg["tiers"]:
        p = t["prize_id"]
        iss = s1["tiers"].get(p, {}).get("issued")
        if iss is None or not (win[p] <= iss <= win[p] + amb):
            inc.append("%s：stats.issued=%s，响应中奖=%d（结果未知请求=%d）" % (p, iss, win[p], amb))
    if not (n_ok <= s1["total_draws"] <= n_ok + amb):
        inc.append("total_draws=%d，成功响应=%d（结果未知请求=%d）" % (s1["total_draws"], n_ok, amb))
    uu_lo = len(u_ok)
    uu_hi = len(set(u_ok) | set(u_amb))
    if not (uu_lo <= s1["unique_users"] <= uu_hi):
        inc.append("unique_users=%d，响应中成功参与用户=%d" % (s1["unique_users"], uu_lo))
    if bad:
        inc.append("%d 个 200 响应字段不合规范（示例：%s）" % (len(bad), bad[0]))
    add(checks, "B", "统计一致（响应 vs /api/stats）", not inc,
        "；".join(inc) or "各档 issued、total_draws=%d、unique_users=%d 与响应一致" % (s1["total_draws"], s1["unique_users"]))
    # ---- c) 单用户上限
    ex_d = [u for u, c in u_ok.items() if c > lim]
    ex_w = [u for u, c in u_win.items() if wlim is not None and c > wlim]
    rem_bad = [u for u, rs in u_rem.items() if any(r < 0 or r > lim - 1 for r in rs)]
    msg = []
    if ex_d:
        msg.append("%d 个用户成功参与次数超过上限 %d（最多 %d 次，如 %s）" % (len(ex_d), lim, max(u_ok[u] for u in ex_d), ex_d[0]))
    if ex_w:
        msg.append("%d 个用户中奖次数超过上限 %s（最多 %d 次）" % (len(ex_w), wlim, max(u_win[u] for u in ex_w)))
    if rem_bad:
        msg.append("%d 个用户的 remaining_chances 超出 [0, %d]" % (len(rem_bad), lim - 1))
    add(checks, "C1", "单用户次数上限生效", not msg,
        "；".join(msg) or "所有用户 成功参与 <= %d、中奖 <= %s，超出部分返回 429" % (lim, wlim if wlim is not None else "不限"))
    exp = min(sc["draws_per_user"], lim)
    mis = [u for u in users if u_ok.get(u, 0) + u_amb.get(u, 0) < exp and u_rej.get(u, 0) > 0]
    add(checks, "C2", "上限内不误拒", not mis,
        ("%d 个用户未用完 %d 次机会就被拒绝（如 %s：成功 %d 次，被拒 %d 次）" % (
            len(mis), exp, mis[0], u_ok.get(mis[0], 0), u_rej.get(mis[0], 0))) if mis else
        "每个用户都拿到了 %d 次成功参与" % exp)
    dup = [u for u, rs in u_rem.items() if len(set(rs)) != len(rs)]
    add(checks, "C3", "remaining_chances 逐次递减（仅报告）", not dup,
        ("%d 个用户出现重复的 remaining_chances（扣减与读取可能不在同一原子操作内）" % len(dup)) if dup else
        "每个用户的 remaining_chances 各不相同", hard=False)
    # ---- e) 结果未知比例 / 库存发完（库存场景）
    if name == "stock":
        ratio = amb / float(len(tasks)) if tasks else 0.0
        add(checks, "U", "结果未知 <= %d%%" % round(AMB_MAX * 100), ratio <= AMB_MAX,
            "结果未知 %d / 请求 %d = %.2f%%（超时、连接错误、5xx 和字段不合规的 200 都算结果未知）" % (
                amb, len(tasks), ratio * 100))
        left = ["%s：库存 %d，已发 %s" % (r["prize_id"], r["stock_total"], r["issued_stats"])
                for r in tier_rows if r["issued_stats"] is not None and r["issued_stats"] < r["stock_total"]]
        if not left:
            fdet = "全部档位库存已发完"
        elif a.audit and a.no_reset:
            fdet = "；".join(left) + "。--no-reset 模式不能自动换种子重跑：请重启服务，加 --seed <其他值> 再跑一次 stock 场景，两次都没发完才判不通过"
        elif a.audit:
            fdet = "；".join(left)
        else:
            fdet = "；".join(left) + "。中奖上限很紧的配置下正确实现也可能发不完；用 --audit（官方配置）时必须全部发完"
        add(checks, "F", "各档库存发完（%s）" % ("审查模式门槛" if a.audit else "仅报告"), not left, fdet, hard=a.audit)
    # ---- d) 概率偏差
    if name == "prob":
        dev = []
        for row in tier_rows:
            obs = row["wins_in_responses"] / float(n_ok) if n_ok else 0.0
            row["observed_rate"] = round(obs, 5)
            row["deviation_pp"] = round((obs - row["probability"]) * 100, 3)
            expect = row["probability"] * n_ok
            if row["wins_in_responses"] == 0 and row["probability"] > 0 and expect >= ZERO_WIN_MIN_EXPECTED:
                dev.append("%s：配置 %.2f%%，%d 次有效抽奖一次都没中出（期望约 %.0f 次）" % (
                    row["prize_id"], row["probability"] * 100, n_ok, expect))
            elif abs(obs - row["probability"]) > PROB_TOL:
                dev.append("%s：配置 %.2f%%，实际 %.2f%%" % (row["prize_id"], row["probability"] * 100, obs * 100))
        rep["no_prize_rate"] = round(n_none / float(n_ok), 5) if n_ok else None
        if n_ok < PROB_MIN_DRAWS:
            add(checks, "D", "概率偏差 <= ±1pp", False, "有效抽奖仅 %d 次，少于 %d 次，无法判定" % (n_ok, PROB_MIN_DRAWS))
        else:
            worst = max(abs(r["deviation_pp"]) for r in tier_rows)
            add(checks, "D", "概率偏差 <= ±1pp（%d 次有效抽奖）" % n_ok, not dev,
                "；".join(dev) or "最大偏差 %.3f 个百分点" % worst)
        if a.strict:
            sdev = ["%s：偏差 %+.3fpp" % (r["prize_id"], r["deviation_pp"]) for r in tier_rows
                    if abs(r["deviation_pp"]) > STRICT_TOL * 100]
            if n_ok < STRICT_MIN_DRAWS:
                add(checks, "D+", "严格概率 <= ±0.5pp（仅报告）", False,
                    "有效抽奖仅 %d 次，少于 %d 次，无法判定" % (n_ok, STRICT_MIN_DRAWS), hard=False)
            else:
                add(checks, "D+", "严格概率 <= ±0.5pp（%d 次有效抽奖，仅报告）" % n_ok, not sdev,
                    "；".join(sdev) or "最大偏差 %.3f 个百分点" % max(abs(r["deviation_pp"]) for r in tier_rows),
                    hard=False)
    # ---- f) 仅报告
    add(checks, "E", "错误率与延迟（仅报告）", True,
        "错误率 %.3f%%，P95 %.1f ms，吞吐 %.0f 次/秒" % (rep["perf"]["error_rate"] * 100,
                                                  rep["perf"]["latency_ms"]["p95"], rep["perf"]["rps"] or 0), hard=False)
    rep["pass"] = all(c["pass"] for c in checks if c["hard"])
    return rep


def fallback_check(cli, base, a):
    """仅报告：第 1 档库存只有 1 份，发完后本应抽中它的请求必须返回未中奖，第 2 档的中奖比例不能明显升高。"""
    key, name = "X3", "库存耗尽后不回落到其他档（仅报告）"
    if len(base["tiers"]) < 2:
        return {"key": key, "name": name, "pass": True, "hard": False, "detail": "只有一个档位，跳过"}
    fb = FALLBACK
    t0, t1 = base["tiers"][0]["prize_id"], base["tiers"][1]["prize_id"]
    now = datetime.now(timezone.utc)
    cfg = {"activity_id": base["activity_id"] + "__chk_fallback", "per_user_draws": fb["draws"], "per_user_wins": None,
           "time_window": {"start": iso(now - timedelta(hours=1)), "end": iso(now + timedelta(hours=6))},
           "tiers": [{"prize_id": t0, "probability": fb["p_top"], "stock_total": 1},
                     {"prize_id": t1, "probability": fb["p_next"], "stock_total": fb["users"] * fb["draws"] * 2}]}
    st, data = cli.once("POST", "/api/reset", cfg)
    if st != 200:
        return {"key": key, "name": name, "pass": False, "hard": False, "detail": "reset HTTP %s" % st}
    tasks = ["chkf%d_u%05d" % (a.seed, i) for i in range(fb["users"]) for _ in range(fb["draws"])]
    random.Random(a.seed).shuffle(tasks)
    results, _ = run_load(cli, tasks, a.threads)
    n_ok = w0 = w1 = 0
    for uid, st, data, dt, ex in results:
        js = parse_json(data) if st == 200 else None
        if not isinstance(js, dict):
            continue
        n_ok += 1
        w0 += js.get("prize_id") == t0
        w1 += js.get("prize_id") == t1
    if n_ok < fb["min_ok"]:
        return {"key": key, "name": name, "pass": False, "hard": False,
                "detail": "有效抽奖仅 %d 次，少于 %d 次，无法判定" % (n_ok, fb["min_ok"])}
    r1 = w1 / float(n_ok)
    ok = r1 <= fb["p_next"] + fb["tol"]
    detail = "%s 库存 1、概率 %.0f%%，%s 概率 %.0f%%：%d 次有效抽奖中 %s 中出 %d 次，%s 中出 %d 次（%.1f%%）" % (
        t0, fb["p_top"] * 100, t1, fb["p_next"] * 100, n_ok, t0, w0, t1, w1, r1 * 100)
    if not ok:
        detail += ("。%s 的中奖比例比配置高出 %.0f 个百分点以上，疑似库存耗尽后回落到其他档（《执行与评分协议》1.1 节第 3 条）；"
                   "如果实现了保底等序列控制，也可能出现这一提示，评委会结合规则页说明和代码复核") % (t1, fb["tol"] * 100)
    return {"key": key, "name": name, "pass": ok, "hard": False, "detail": detail}


def extras(cli, cfg, base, a):
    """仅报告：缺少 user_id 应返回 400；库存耗尽后不回落；时间窗口外应返回 403。"""
    out = []
    try:
        st, _ = cli.once("POST", "/api/draw", raw=b"{}")
        out.append({"key": "X1", "name": "缺少 user_id 返回 400（仅报告）", "pass": st == 400, "hard": False,
                    "detail": "HTTP %s" % st})
        if not a.no_reset:
            out.append(fallback_check(cli, base, a))
            past = dict(cfg)
            now = datetime.now(timezone.utc)
            past["time_window"] = {"start": iso(now - timedelta(days=2)), "end": iso(now - timedelta(days=1))}
            past["activity_id"] = cfg["activity_id"] + "__ended"
            st, _ = cli.once("POST", "/api/reset", past)
            st2, _ = cli.once("POST", "/api/draw", {"user_id": "chk_after_end"})
            out.append({"key": "X2", "name": "活动时间窗口外返回 403（仅报告）", "pass": st == 200 and st2 == 403,
                        "hard": False, "detail": "reset HTTP %s，draw HTTP %s" % (st, st2)})
    except Exception as e:
        out.append({"key": "X", "name": "附加检查", "pass": False, "hard": False, "detail": repr(e)})
    return out


# ----------------------------------------------------------------------------- 参考分
def reference_scores(report):
    """按《验收项目与评分细则》ENG-01 / ENG-02 / ENG-05 的规则，从本报告算参考分。"""
    scs = report["scenarios"]
    names = sorted(s["name"] for s in scs)
    notes = []
    if names != ["prob", "stock"]:
        notes.append("本报告只含 %s 场景；ENG-01、ENG-02 需与另一场景的报告合起来看，每项取较差的值" % "/".join(names))
    if not report["official_params"]:
        notes.append("参数低于官方值，参考分不代表复跑结果")
    perf = [s["perf"] for s in scs if "perf" in s]
    if perf:
        er = max(p["error_rate"] for p in perf)
        p95 = max(p["latency_ms"]["p95"] for p in perf)
        s_er = 2 if er == 0 else (1 if er <= 0.01 else 0)
        s_lat = 2 if p95 <= 100 else (1 if p95 <= 300 else 0)
        eng01 = {"score": s_er + s_lat, "max": 4, "error_rate": er, "p95_ms": p95,
                 "detail": "错误率 %.3f%% 得 %d 分，P95 %.1f ms 得 %d 分（各取场景中较差的值）" % (er * 100, s_er, p95, s_lat)}
    else:
        eng01 = {"score": 0, "max": 4, "detail": "没有完成压测的场景"}
    c3 = [c for s in scs for c in s["checks"] if c["key"] == "C3"]
    xs = dict((c["key"], c) for c in report.get("extras", []))
    items = {"C3": bool(c3) and all(c["pass"] for c in c3),
             "X1": bool(xs.get("X1", {}).get("pass")), "X2": bool(xs.get("X2", {}).get("pass"))}
    if "X2" not in xs:
        notes.append("未检查 X2（需要 /api/reset），按 0 分计")
    eng02 = {"score": sum(items.values()), "max": 3, "items": items}
    dp = [c for s in scs for c in s["checks"] if c["key"] == "D+"]
    if not report["params"]["strict"]:
        eng05 = {"score": None, "max": 1, "detail": "未加 --strict，未计算"}
    elif not dp:
        eng05 = {"score": None, "max": 1, "detail": "本报告没有 prob 场景，未计算"}
    else:
        eng05 = {"score": int(all(c["pass"] for c in dp)), "max": 1}
    return {"note": "参考分，正式成绩以评委机器上的复跑结果为准", "ENG-01": eng01, "ENG-02": eng02,
            "ENG-05": eng05, "notes": notes}


# ----------------------------------------------------------------------------- 输出
def summary(report):
    L = []
    L.append("=" * 72)
    L.append("O4 可靠性门槛压测  %s  队伍：%s" % (CHECKER_VERSION, report["team"] or "(未填写)"))
    L.append("服务：%s   模式：%s%s   配置：%s" % (report["base_url"], report["mode"],
                                          "（审查模式）" if report["audit"] else "", report["config_file"]))
    for sc in report["scenarios"]:
        L.append("-" * 72)
        L.append("场景 [%s]  用户 %d × 每人请求 %d 次，线程 %d，种子 %d" % (
            sc["name"], sc["users"], sc["draws_per_user"], report["params"]["threads"], sc["seed"]))
        if "audit_first_attempt" in sc:
            fa = sc["audit_first_attempt"]
            L.append("  审查模式：第 1 次（种子 %d）有档位没发完（%s），已换种子 %d 重跑，以下是第 2 次的结果" % (
                fa["seed"], fa["detail"], sc["seed"]))
        if "requests" in sc:
            r, p = sc["requests"], sc["perf"]
            L.append("  请求 %d：成功 %d（中奖 %d / 未中 %d），状态码 %s，结果未知 %d" % (
                r["sent"], r["ok_200"], r["wins"], r["no_prize"], json.dumps(r["status_counts"]), r["ambiguous"]))
            L.append("  耗时 %.2fs，吞吐 %.0f 次/秒，P50 %.1f ms，P95 %.1f ms，P99 %.1f ms，错误率 %.3f%%" % (
                p["elapsed_s"], p["rps"] or 0, p["latency_ms"]["p50"], p["latency_ms"]["p95"],
                p["latency_ms"]["p99"], p["error_rate"] * 100))
            L.append("  %-14s %8s %8s %10s %10s %s" % ("档位", "概率", "库存", "stats已发", "响应中奖", "实际比例/偏差"))
            for t in sc.get("tiers", []):
                extra = ""
                if "observed_rate" in t:
                    extra = "%.2f%% / %+.2fpp" % (t["observed_rate"] * 100, t["deviation_pp"])
                L.append("  %-14s %7.2f%% %8d %10s %10d %s" % (t["prize_id"], t["probability"] * 100, t["stock_total"],
                                                             t["issued_stats"], t["wins_in_responses"], extra))
        for c in sc["checks"]:
            L.append("  [%s] %-3s %s —— %s" % ("通过" if c["pass"] else ("未通过" if c["hard"] else "提示"),
                                            c["key"], c["name"], c["detail"]))
    if report.get("extras"):
        L.append("-" * 72)
        for c in report["extras"]:
            L.append("  [%s] %-3s %s —— %s" % ("通过" if c["pass"] else "提示", c["key"], c["name"], c["detail"]))
    rs = report.get("reference_scores")
    if rs:
        L.append("-" * 72)
        e5 = rs["ENG-05"]
        L.append("参考分（正式成绩以评委复跑为准）：ENG-01 %d/4，ENG-02 %d/3（C3 %s，X1 %s，X2 %s），ENG-05 %s" % (
            rs["ENG-01"]["score"], rs["ENG-02"]["score"],
            *["得分" if rs["ENG-02"]["items"][k] else "0 分" for k in ("C3", "X1", "X2")],
            "%d/1" % e5["score"] if e5["score"] is not None else e5["detail"]))
        L.append("  ENG-01：%s" % rs["ENG-01"]["detail"])
        for n in rs["notes"]:
            L.append("  注意：%s" % n)
    L.append("=" * 72)
    if not report["official_params"]:
        L.append("注意：本次参数低于官方门槛参数（见《执行与评分协议》），报告仅供自测，不能作为提交报告。")
    L.append("结论：%s   报告：%s" % ("通过门槛" if report["pass"] else "未通过门槛", report["report_path"]))
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description="O4 可靠性门槛压测器（主办方统一版本）")
    ap.add_argument("--base-url", default="http://127.0.0.1:8000", help="选手服务地址，如 http://127.0.0.1:8000")
    ap.add_argument("--config", default="activity_config.example.json", help="活动配置（读取 per_user_draws / per_user_wins / tiers）")
    ap.add_argument("--users", type=int, default=400, help="场景 stock 的用户数（默认 400）")
    ap.add_argument("--draws-per-user", type=int, default=None, help="场景 stock 每个用户发起的请求数（默认 = 上限 + 2）")
    ap.add_argument("--prob-users", type=int, default=500, help="场景 prob 的用户数（默认 500）")
    ap.add_argument("--prob-draws-per-user", type=int, default=50, help="场景 prob 每人次数上限（默认 50；每人实际请求 = 上限 + 1）")
    ap.add_argument("--threads", type=int, default=64, help="并发线程数（默认 64）")
    ap.add_argument("--timeout", type=float, default=10.0, help="单请求超时秒数（默认 10）")
    ap.add_argument("--seed", type=int, default=2026, help="随机种子（用户编号与请求顺序；评委复跑会换种子）")
    ap.add_argument("--scenario", choices=["all", "stock", "prob"], default="all", help="要运行的场景")
    ap.add_argument("--strict", action="store_true", help="严格概率模式：概率场景提高到 >= 100,000 次抽奖，额外报告 ±0.5pp（不影响门槛）")
    ap.add_argument("--audit", action="store_true", help="审查模式：忽略 --config，使用内置官方配置（同 03_样例数据/activity_config.min.json），库存场景各档必须发完；只有这一项没通过时自动换种子重跑一次")
    ap.add_argument("--no-reset", action="store_true", help="服务不支持 /api/reset：需先用 --dump-configs 导出的场景配置启动服务，且每次只跑一个场景")
    ap.add_argument("--reset-token", default=os.environ.get("O4_RESET_TOKEN"), help="POST /api/reset 时携带的 X-Reset-Token（可选）")
    ap.add_argument("--dump-configs", metavar="DIR", default=None, help="只导出场景配置 stock.json / prob.json 到 DIR，不压测")
    ap.add_argument("--team", default="", help="队伍名称（写入报告）")
    ap.add_argument("--out", default="checker_report.json", help="JSON 报告路径")
    a = ap.parse_args()
    a.stock_users = a.users
    a.stock_draws_per_user = a.draws_per_user
    if min(a.users, a.threads, a.prob_users, a.prob_draws_per_user) < 1:
        raise SystemExit("参数必须为正整数")
    if a.strict and a.prob_users * a.prob_draws_per_user < STRICT_MIN_DRAWS:
        # 严格模式：按每人次数上限补足概率场景的用户数
        a.prob_users = -(-STRICT_MIN_DRAWS // a.prob_draws_per_user)
    if a.audit:
        print("审查模式：使用内置官方配置（与 03_样例数据/activity_config.min.json 相同），忽略 --config")
        cfg_raw = OFFICIAL_MIN_CONFIG.encode("utf-8")
        base = parse_min_config(json.loads(OFFICIAL_MIN_CONFIG))
        cfg_name = "内置官方配置（activity_config.min.json）"
    else:
        with open(a.config, "rb") as f:
            cfg_raw = f.read()
        base = load_min_config(a.config)
        cfg_name = os.path.basename(a.config)
    scen = build_scenarios(base, a, fixed_window=bool(a.no_reset or a.dump_configs))
    if a.dump_configs:
        os.makedirs(a.dump_configs, exist_ok=True)
        for k, v in scen.items():
            p = os.path.join(a.dump_configs, k + ".json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump(v["config"], f, ensure_ascii=False, indent=2)
            print("已导出 %s（%d 用户 × %d 次请求）" % (p, v["users"], v["draws_per_user"]))
        return 0
    if a.no_reset and a.scenario == "all":
        raise SystemExit("--no-reset 模式下请用 --scenario stock 或 --scenario prob 分别运行（每次运行前用对应配置重启服务）")
    names = ["stock", "prob"] if a.scenario == "all" else [a.scenario]
    cli = Client(a.base_url, a.timeout, a.reset_token)
    try:
        st, _ = cli.once("GET", "/api/stats")
    except Exception as e:
        print("无法连接 %s：%r" % (a.base_url, e))
        return 2
    rng = random.Random(a.seed)
    with open(os.path.abspath(__file__), "rb") as f:
        me = hashlib.sha256(f.read()).hexdigest()
    report = {
        "task": "O4", "checker_version": CHECKER_VERSION, "checker_sha256": me,
        "generated_at": datetime.now(timezone.utc).isoformat(), "team": a.team, "base_url": a.base_url,
        "mode": "no-reset" if a.no_reset else "reset", "audit": a.audit, "config_file": cfg_name,
        "config_sha256": hashlib.sha256(cfg_raw).hexdigest(), "base_config": base,
        "params": {"users": a.users, "draws_per_user": scen["stock"]["draws_per_user"], "prob_users": a.prob_users,
                   "prob_draws_per_user": a.prob_draws_per_user, "threads": a.threads, "timeout": a.timeout,
                   "seed": a.seed, "scenario": a.scenario, "strict": a.strict},
        "env": {"python": platform.python_version(), "platform": platform.platform()},
        "scenarios": [],
    }
    for nm in names:
        rep = run_scenario(cli, nm, scen[nm], a, rng)
        fails = [c for c in rep["checks"] if c["hard"] and not c["pass"]]
        if a.audit and not a.no_reset and [c["key"] for c in fails] == ["F"]:
            # 审查模式：只有“库存发完”没通过时，换一个种子重跑一次，两次都没发完才判不通过
            first = {"seed": rep["seed"], "detail": fails[0]["detail"], "tiers": rep.get("tiers")}
            rep = run_scenario(cli, nm, scen[nm], a, random.Random(a.seed + 1), seed=a.seed + 1)
            rep["audit_first_attempt"] = first
        report["scenarios"].append(rep)
    report["extras"] = extras(cli, scen[names[-1]]["config"], base, a)
    report["official_params"] = (a.users >= OFFICIAL["stock_users"] and a.threads >= OFFICIAL["threads"] and
                                 a.prob_users * a.prob_draws_per_user >= OFFICIAL["prob_draws"] and
                                 (a.draws_per_user is None or a.draws_per_user > base["per_user_draws"]))
    report["reference_scores"] = reference_scores(report)
    report["pass"] = all(s.get("pass") for s in report["scenarios"])
    report["summary"] = dict((s["name"], s.get("pass")) for s in report["scenarios"])
    report["report_path"] = a.out
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(summary(report))
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
