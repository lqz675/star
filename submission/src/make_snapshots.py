# -*- coding: utf-8 -*-
"""Create before/after stats snapshots for the in-progress M02 modification.

Start the service first, then run:
    python make_snapshots.py --base-url http://127.0.0.1:8000
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SNAP_DIR = os.path.join(ROOT, "stats_snapshots")


def request(base, method, path, body=None):
    data = None
    headers = {"Content-Type": "application/json"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:8000")
    ap.add_argument("--draws", type=int, default=150)
    args = ap.parse_args()
    base = args.base_url.rstrip("/")
    os.makedirs(SNAP_DIR, exist_ok=True)

    with open(os.path.join(ROOT, "eval_outputs", "G07.json"), encoding="utf-8") as f:
        before_cfg = json.load(f)["config"]
    with open(os.path.join(ROOT, "eval_outputs", "M02.json"), encoding="utf-8") as f:
        after_cfg = json.load(f)["config"]

    now = datetime.now().astimezone()
    local_start = (now - timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)
    local_end = (now + timedelta(hours=6)).replace(minute=0, second=0, microsecond=0)
    window = {"start": local_start.isoformat(), "end": local_end.isoformat(),
              "timezone": before_cfg["time_window"]["timezone"]}
    before_cfg = dict(before_cfg)
    after_cfg = dict(after_cfg)
    before_cfg["time_window"] = window
    after_cfg["time_window"] = window

    request(base, "POST", "/api/reset", before_cfg)
    users = ["snap_u%03d" % i for i in range(args.draws)]
    ok = 0
    for uid in users:
        try:
            res = request(base, "POST", "/api/draw", {"user_id": uid})
            if isinstance(res, dict) and "remaining_chances" in res:
                ok += 1
        except urllib.error.HTTPError:
            pass
    stats_before = request(base, "GET", "/api/stats")
    before = {"task_id": "M02", "taken_at": datetime.now().astimezone().isoformat(timespec="seconds"),
              "stats": stats_before}
    with open(os.path.join(SNAP_DIR, "M02_before.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(before, f, ensure_ascii=False, indent=2)
    print("before:", stats_before["total_draws"], stats_before["unique_users"],
          [(t["prize_id"], t["issued"]) for t in stats_before["tiers"]])

    request(base, "POST", "/api/admin/apply",
            {"config": after_cfg, "preserve_data": True, "label": "M02 进行中修改（保留数据）"})
    time.sleep(1.2)  # keep the two snapshots visibly sequential (distinct taken_at)
    stats_after = request(base, "GET", "/api/stats")
    after = {"task_id": "M02", "taken_at": datetime.now().astimezone().isoformat(timespec="seconds"),
             "stats": stats_after}
    with open(os.path.join(SNAP_DIR, "M02_after.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(after, f, ensure_ascii=False, indent=2)
    print("after:", stats_after["total_draws"], stats_after["unique_users"],
          [(t["prize_id"], t["issued"]) for t in stats_after["tiers"]])
    if stats_before["total_draws"] == stats_after["total_draws"] and \
            stats_before["unique_users"] == stats_after["unique_users"]:
        print("PASS: totals preserved; draws =", ok)
    else:
        print("FAIL: totals changed")
        return 1
    want = {t["prize_id"]: t["stock_total"] for t in after_cfg["tiers"]}
    got = {t["prize_id"]: t["stock_total"] for t in stats_after["tiers"]}
    if want == got:
        print("PASS: stock totals match M02 config")
    else:
        print("FAIL: stock totals mismatch", want, got)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
