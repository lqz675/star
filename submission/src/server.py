# -*- coding: utf-8 -*-
"""O4 Starwish - unified draw service and operator console.

Standard library only.  Start with:
    python server.py --port 8000
"""
import argparse
import copy
import json
import mimetypes
import os
import random
import re
import threading
import traceback
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import config_gen

HERE = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(HERE, "web")
DEFAULT_CONFIG = os.path.join(HERE, "demo_config.json")
MAX_BODY = 256 * 1024
MAX_USER_ID = 128


def parse_iso(value):
    if not isinstance(value, str):
        raise ValueError("时间必须是字符串")
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError("时间必须带时区偏移")
    return dt


def load_zone(name):
    if not name:
        return None
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:
        return None


def parse_activity(cfg):
    if not isinstance(cfg, dict):
        raise ValueError("配置必须是 JSON 对象")
    lim = cfg.get("limits") or {}
    draws = cfg.get("per_user_draws", lim.get("per_user_draws"))
    wins = cfg.get("per_user_wins", lim.get("per_user_wins"))
    if not isinstance(draws, int) or isinstance(draws, bool) or draws < 1:
        raise ValueError("per_user_draws 必须是 >= 1 的整数")
    if wins is not None and (not isinstance(wins, int) or isinstance(wins, bool) or wins < 0):
        raise ValueError("per_user_wins 必须是 >= 0 的整数或 null")
    tiers = []
    raw_tiers = cfg.get("tiers")
    if not isinstance(raw_tiers, list) or not raw_tiers:
        raise ValueError("tiers 必须是非空数组")
    for t in raw_tiers:
        try:
            tier = {"prize_id": str(t["prize_id"]), "probability": float(t["probability"]),
                    "stock_total": int(t["stock_total"])}
        except (TypeError, KeyError, ValueError):
            raise ValueError("每个档位需要 prize_id、probability、stock_total")
        if tier["probability"] < 0 or tier["stock_total"] < 0:
            raise ValueError("probability 与 stock_total 不能为负数")
        if not tier["prize_id"]:
            raise ValueError("prize_id 不能为空")
        tiers.append(tier)
    if len({t["prize_id"] for t in tiers}) != len(tiers):
        raise ValueError("prize_id 必须唯一")
    if sum(t["probability"] for t in tiers) > 1 + 1e-9:
        raise ValueError("各档 probability 之和不能超过 1")
    tw = cfg.get("time_window") or {}
    start = parse_iso(tw.get("start"))
    end = parse_iso(tw.get("end"))
    if start >= end:
        raise ValueError("time_window.start 必须早于 end")
    tz_name = tw.get("timezone") if isinstance(tw, dict) else None
    reset = lim.get("reset_period", "none")
    if reset not in ("none", "daily"):
        raise ValueError("reset_period 只能是 none 或 daily")
    return {"raw": copy.deepcopy(cfg), "activity_id": str(cfg.get("activity_id", "unnamed")),
            "per_user_draws": draws, "per_user_wins": wins, "reset_period": reset,
            "tiers": tiers, "start": start, "end": end, "tz": load_zone(tz_name), "tz_name": tz_name}


class Activity(object):
    def __init__(self, conf):
        self.conf = conf
        self.issued = {t["prize_id"]: 0 for t in conf["tiers"]}
        self.user_draws = {}
        self.user_days = {}
        self.user_wins = {}
        self.seen = set()
        self.total_draws = 0
        self.rng = random.Random()
        self.created_at = datetime.now(timezone.utc)

    def status(self, now):
        if now < self.conf["start"]:
            return "upcoming"
        if now > self.conf["end"]:
            return "ended"
        return "open"

    def day_key(self, now):
        if self.conf.get("tz") is not None:
            try:
                return now.astimezone(self.conf["tz"]).strftime("%Y-%m-%d")
            except Exception:
                pass
        return now.astimezone(self.conf["start"].tzinfo).strftime("%Y-%m-%d")

    def used(self, uid, now):
        if self.conf["reset_period"] == "daily":
            return self.user_days.get(uid, {}).get(self.day_key(now), 0)
        return self.user_draws.get(uid, 0)

    def record_draw(self, uid, now, used):
        if self.conf["reset_period"] == "daily":
            self.user_days.setdefault(uid, {})[self.day_key(now)] = used + 1
        else:
            self.user_draws[uid] = used + 1

    def remaining(self, uid, now=None):
        now = now or datetime.now(timezone.utc)
        if self.status(now) != "open":
            return 0
        return max(0, self.conf["per_user_draws"] - self.used(uid, now))

    def pick_tier(self):
        r = self.rng.random()
        acc = 0.0
        for t in self.conf["tiers"]:
            acc += t["probability"]
            if r < acc:
                return t
        return None

    def stats(self, now=None):
        now = now or datetime.now(timezone.utc)
        return {
            "activity_id": self.conf["activity_id"],
            "status": self.status(now),
            "server_time": now.isoformat(timespec="seconds"),
            "tiers": [{"prize_id": t["prize_id"], "stock_total": t["stock_total"],
                       "issued": self.issued[t["prize_id"]]} for t in self.conf["tiers"]],
            "total_draws": self.total_draws,
            "unique_users": len(self.seen),
        }

    def public(self, now=None):
        now = now or datetime.now(timezone.utc)
        raw = self.conf["raw"]
        tiers = []
        for t in self.conf["tiers"]:
            src = next((x for x in raw.get("tiers", []) if str(x.get("prize_id")) == t["prize_id"]), {})
            tiers.append({
                "prize_id": t["prize_id"], "probability": t["probability"],
                "stock_total": t["stock_total"], "issued": self.issued[t["prize_id"]],
                "stock_left": max(0, t["stock_total"] - self.issued[t["prize_id"]]),
                "reward": src.get("reward"), "i18n": src.get("i18n", {}), "display": src.get("display", {}),
            })
        return {
            "activity_id": self.conf["activity_id"], "gameplay": raw.get("gameplay", "mystery_box"),
            "region": raw.get("region", ""), "locales": raw.get("locales", ["zh-CN", "en"]),
            "default_locale": raw.get("default_locale", "zh-CN"), "time_window": raw.get("time_window"),
            "limits": {"per_user_draws": self.conf["per_user_draws"],
                       "per_user_wins": self.conf["per_user_wins"],
                       "reset_period": self.conf["reset_period"]},
            "tiers": tiers, "copy": raw.get("copy", {}), "theme": raw.get("theme", {}),
            "no_prize": raw.get("no_prize", {}), "status": self.status(now),
            "server_time": now.isoformat(timespec="seconds"),
        }

    def draw(self, uid, now=None):
        now = now or datetime.now(timezone.utc)
        if self.status(now) != "open":
            return 403, {"error": "activity_not_open", "message": "活动不在开放时间内",
                         "status": self.status(now), "server_time": now.isoformat(timespec="seconds")}
        used = self.used(uid, now)
        if used >= self.conf["per_user_draws"]:
            return 429, {"error": "no_chances_left", "remaining_chances": 0,
                         "server_time": now.isoformat(timespec="seconds")}
        tier = self.pick_tier()
        wins = self.user_wins.get(uid, 0)
        if tier is not None:
            if self.conf["per_user_wins"] is not None and wins >= self.conf["per_user_wins"]:
                tier = None
            elif self.issued[tier["prize_id"]] >= tier["stock_total"]:
                tier = None
        self.record_draw(uid, now, used)
        self.seen.add(uid)
        self.total_draws += 1
        if tier is not None:
            self.user_wins[uid] = wins + 1
            self.issued[tier["prize_id"]] += 1
        remaining = self.conf["per_user_draws"] - (used + 1)
        return 200, {"prize_id": tier["prize_id"] if tier else None,
                     "remaining_chances": remaining,
                     "wins": self.user_wins.get(uid, 0),
                     "server_time": now.isoformat(timespec="seconds")}

    def apply_preserving(self, new_conf):
        for t in new_conf["tiers"]:
            if t["prize_id"] in self.issued and self.issued[t["prize_id"]] > t["stock_total"]:
                raise ValueError("档位 %s 的新库存 %d 小于已发放数量 %d" % (
                    t["prize_id"], t["stock_total"], self.issued[t["prize_id"]]))
        old_issued = self.issued
        self.conf = new_conf
        self.issued = {t["prize_id"]: old_issued.get(t["prize_id"], 0) for t in new_conf["tiers"]}


class App(object):
    def __init__(self, conf):
        self.lock = threading.RLock()
        self.activity = Activity(conf)
        self.versions = []
        self._version_seq = 0
        self._append_version("初始版本")

    def _append_version(self, label):
        self._version_seq += 1
        v = {"version": self._version_seq, "label": label or "版本 %d" % self._version_seq,
             "applied_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "activity_id": self.activity.conf["activity_id"],
             "config": copy.deepcopy(self.activity.conf["raw"])}
        self.versions.append(v)
        return v

    def stats(self):
        with self.lock:
            return self.activity.stats()

    def public(self):
        with self.lock:
            return self.activity.public()

    def me(self, uid):
        with self.lock:
            now = datetime.now(timezone.utc)
            return {"user_id": uid, "remaining_chances": self.activity.remaining(uid, now),
                    "used": self.activity.used(uid, now),
                    "wins": self.activity.user_wins.get(uid, 0),
                    "limits": {"per_user_draws": self.activity.conf["per_user_draws"],
                               "per_user_wins": self.activity.conf["per_user_wins"],
                               "reset_period": self.activity.conf["reset_period"]},
                    "status": self.activity.status(now),
                    "server_time": now.isoformat(timespec="seconds")}

    def draw(self, uid):
        with self.lock:
            return self.activity.draw(uid)

    def reset(self, cfg):
        with self.lock:
            conf = parse_activity(cfg)
            self.activity = Activity(conf)
            self.versions = []
            self._version_seq = 0
            self._append_version("压测/演示重置")

    def apply(self, cfg, preserve_data, label):
        with self.lock:
            conf = parse_activity(cfg)
            errors = config_gen.validate_config(cfg)
            if errors:
                raise ValueError("；".join(errors))
            if preserve_data:
                self.activity.apply_preserving(conf)
                version = self._append_version(label or "进行中修改（保留数据）")
            else:
                self.activity = Activity(conf)
                version = self._append_version(label or "新建活动")
            return {"ok": True, "version": {k: v for k, v in version.items() if k != "config"},
                    "stats": self.activity.stats(),
                    "summary": config_gen.summary(self.activity.conf["raw"])}

    def rollback(self, version_no):
        with self.lock:
            found = None
            for v in self.versions:
                if int(v["version"]) == int(version_no):
                    found = v
                    break
            if not found:
                raise ValueError("找不到版本 %s" % version_no)
            conf = parse_activity(found["config"])
            self.activity.apply_preserving(conf)
            v = self._append_version("回滚到版本 %d" % int(version_no))
            return {"ok": True, "version": {k: val for k, val in v.items() if k != "config"},
                    "stats": self.activity.stats(), "summary": config_gen.summary(self.activity.conf["raw"])}

    def versions_public(self):
        with self.lock:
            return [{"version": v["version"], "label": v["label"], "applied_at": v["applied_at"],
                     "activity_id": v["activity_id"],
                     "summary": config_gen.summary(v["config"])} for v in self.versions]

    def current_config(self):
        with self.lock:
            return copy.deepcopy(self.activity.conf["raw"])


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 256


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "O4Starwish/1.0"

    def log_message(self, fmt, *args):
        pass

    @property
    def app(self):
        return self.server.app

    def send_bytes(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def send_json(self, status, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_bytes(status, body, "application/json; charset=utf-8")

    def read_json(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None, "Content-Length 不合法"
        if n < 0 or n > MAX_BODY:
            return None, "请求体过大"
        raw = self.rfile.read(n) if n else b""
        try:
            return json.loads(raw.decode("utf-8")), None
        except (UnicodeDecodeError, ValueError):
            return None, "请求体必须是 UTF-8 编码的 JSON"

    def path_only(self):
        return urlparse(self.path).path

    def serve_static(self, rel):
        safe = os.path.realpath(os.path.join(WEB_DIR, rel))
        if not safe.startswith(os.path.realpath(WEB_DIR) + os.sep):
            return self.send_json(404, {"error": "not_found"})
        if not os.path.isfile(safe):
            return self.send_json(404, {"error": "not_found"})
        ctype = mimetypes.guess_type(safe)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        with open(safe, "rb") as f:
            body = f.read()
        self.send_bytes(200, body, ctype)

    def do_GET(self):
        path = self.path_only()
        try:
            if path == "/api/stats":
                return self.send_json(200, self.app.stats())
            if path == "/api/activity":
                return self.send_json(200, self.app.public())
            if path == "/api/me":
                uid = (parse_qs(urlparse(self.path).query).get("user_id") or [""])[0]
                if not isinstance(uid, str) or not (1 <= len(uid) <= MAX_USER_ID):
                    return self.send_json(400, {"error": "bad_request", "message": "user_id 不合法"})
                return self.send_json(200, self.app.me(uid))
            if path == "/api/health":
                return self.send_json(200, {"ok": True, "server_time": datetime.now(timezone.utc).isoformat()})
            if path == "/api/admin/versions":
                return self.send_json(200, {"versions": self.app.versions_public()})
            if path == "/api/admin/config":
                return self.send_json(200, {"config": self.app.current_config()})
            if path == "/api/admin/export":
                return self.send_json(200, {"min_config": config_gen.min_config(self.app.current_config())})
            if path == "/api/admin/summary":
                return self.send_json(200, {"summary": config_gen.summary(self.app.current_config()),
                                            "stats": self.app.stats()})
            if path == "/admin":
                return self.serve_static("admin.html")
            if path in ("/", "/index.html"):
                return self.serve_static("index.html")
            if path == "/favicon.ico":
                return self.send_bytes(204, b"", "image/x-icon")
            if path.startswith("/static/"):
                return self.serve_static(path[len("/static/"):])
            return self.send_json(404, {"error": "not_found"})
        except Exception:
            traceback.print_exc()
            return self.send_json(500, {"error": "internal_error"})

    def do_POST(self):
        path = self.path_only()
        body, err = self.read_json()
        if path == "/api/draw":
            if err:
                return self.send_json(400, {"error": "bad_request", "message": err})
            uid = body.get("user_id") if isinstance(body, dict) else None
            if not isinstance(uid, str) or not (1 <= len(uid) <= MAX_USER_ID):
                return self.send_json(400, {"error": "bad_request", "message": "user_id 必须是 1–128 个字符的字符串"})
            try:
                status, obj = self.app.draw(uid)
                return self.send_json(status, obj)
            except Exception:
                traceback.print_exc()
                return self.send_json(500, {"error": "internal_error"})
        if path == "/api/reset":
            token = self.server.reset_token
            if token and self.headers.get("X-Reset-Token") != token:
                return self.send_json(401, {"error": "unauthorized"})
            if err:
                return self.send_json(400, {"error": "bad_request", "message": err})
            try:
                self.app.reset(body)
                return self.send_json(200, {"ok": True, "activity_id": body.get("activity_id")})
            except ValueError as e:
                return self.send_json(400, {"error": "invalid_config", "message": str(e)})
            except Exception:
                traceback.print_exc()
                return self.send_json(500, {"error": "internal_error"})
        if path.startswith("/api/admin/"):
            if err:
                return self.send_json(400, {"error": "bad_request", "message": err})
            try:
                return self.handle_admin(path, body if isinstance(body, dict) else {})
            except ValueError as e:
                return self.send_json(400, {"error": "invalid_request", "message": str(e)})
            except Exception:
                traceback.print_exc()
                return self.send_json(500, {"error": "internal_error"})
        return self.send_json(404, {"error": "not_found"})

    def handle_admin(self, path, body):
        if path == "/api/admin/generate":
            prompt = body.get("prompt")
            if not isinstance(prompt, str) or not prompt.strip():
                raise ValueError("prompt 不能为空")
            res = config_gen.generate(prompt)
            return self.send_json(200, self.admin_result(res, None))
        if path in ("/api/admin/modify", "/api/admin/reuse"):
            prompt = body.get("prompt")
            if not isinstance(prompt, str) or not prompt.strip():
                raise ValueError("prompt 不能为空")
            base = self.app.current_config()
            res = config_gen.generate(prompt, base=base)
            return self.send_json(200, self.admin_result(res, base))
        if path == "/api/admin/validate":
            cfg = body.get("config")
            errors = config_gen.validate_config(cfg)
            return self.send_json(200, {"ok": not errors, "errors": errors})
        if path == "/api/admin/apply":
            cfg = body.get("config")
            if not isinstance(cfg, dict):
                raise ValueError("config 必须是对象")
            preserve = bool(body.get("preserve_data", False))
            label = body.get("label") or ("进行中修改" if preserve else "运营确认生效")
            res = self.app.apply(cfg, preserve, label)
            return self.send_json(200, res)
        if path == "/api/admin/rollback":
            version = body.get("version")
            if version is None:
                raise ValueError("缺少 version")
            return self.send_json(200, self.app.rollback(version))
        return self.send_json(404, {"error": "not_found"})

    def admin_result(self, res, base):
        cfg = res.get("config")
        errors = config_gen.validate_config(cfg) if isinstance(cfg, dict) else list(res.get("errors", []))
        out = {
            "status": res.get("status"),
            "config": cfg,
            "issues": res.get("issues", []),
            "questions": res.get("questions", []),
            "changes": res.get("changes", []),
            "validation": {"passed": not errors, "errors": errors},
            "summary": config_gen.summary(cfg) if isinstance(cfg, dict) else "",
        }
        if isinstance(cfg, dict):
            out["min_config"] = config_gen.min_config(cfg)
        if base is not None:
            out["diff"] = res.get("changes", [])
        return out


def main():
    ap = argparse.ArgumentParser(description="O4 Starwish draw service")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    args = ap.parse_args()
    try:
        with open(args.config, encoding="utf-8") as f:
            cfg = json.load(f)
        conf = parse_activity(cfg)
    except (OSError, ValueError) as e:
        raise SystemExit("无法加载配置 %s：%s" % (args.config, e))
    app = App(conf)
    srv = Server((args.host, args.port), Handler)
    srv.daemon_threads = True
    srv.app = app
    srv.reset_token = os.environ.get("O4_RESET_TOKEN") or None
    print("O4 Starwish 服务已启动：http://%s:%d  活动：%s" % (args.host, args.port, conf["activity_id"]))
    print("运营工作台：http://%s:%d/admin  reset token：%s" % (args.host, args.port, "已启用" if srv.reset_token else "未启用"))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
