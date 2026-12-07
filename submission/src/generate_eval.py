# -*- coding: utf-8 -*-
"""Generate the 14 evaluation outputs and their generation logs.

Run from the submission directory:
    python src/generate_eval.py --inputs <path to inputs.json>

The generator is deterministic, so the outputs can be reproduced offline.
"""
import argparse
import hashlib
import json
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import config_gen  # noqa: E402

MODEL_NAME = "o4-config-gen-1.0 (offline deterministic generator)"


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", default=os.path.join(ROOT, "..", "O4_一键小游戏_资料包", "06_需求评测集", "inputs.json"))
    ap.add_argument("--outdir", default=ROOT)
    args = ap.parse_args()

    with open(args.inputs, encoding="utf-8-sig") as f:
        rows = json.load(f)
    by_id = {r["task_id"]: r for r in rows}
    eval_dir = os.path.join(args.outdir, "eval_outputs")
    log_dir = os.path.join(args.outdir, "ai_log")
    os.makedirs(eval_dir, exist_ok=True)
    os.makedirs(log_dir, exist_ok=True)

    outputs = {}
    for row in rows:
        tid = row["task_id"]
        prompt = row["input_text"]
        base_cfg = None
        if row.get("base_task"):
            base_out = outputs.get(row["base_task"])
            if not base_out or not isinstance(base_out.get("config"), dict):
                raise SystemExit("base task %s not generated before %s" % (row["base_task"], tid))
            base_cfg = base_out["config"]
        res = config_gen.generate(prompt, base=base_cfg, base_task=row.get("base_task"))
        status = res.get("status", "failed")
        cfg = res.get("config")
        errors = config_gen.validate_config(cfg) if isinstance(cfg, dict) else list(res.get("errors", []))
        if isinstance(cfg, dict) and errors:
            print("[%s] validation errors: %s" % (tid, errors))
        out = {"task_id": tid, "input_text": prompt, "status": status}
        if tid.startswith("M"):
            out["base_task"] = row.get("base_task")
            out["config"] = cfg
            out["changes"] = res.get("changes", [])
        elif tid.startswith("X"):
            out["config"] = None
            out["issues"] = res.get("issues", [])
            out["questions"] = res.get("questions", [])
        else:
            out["config"] = cfg
        out["manual_edits"] = []
        out["log_ref"] = "ai_log/%s.json" % tid
        out_path = os.path.join(eval_dir, tid + ".json")
        write_json(out_path, out)
        outputs[tid] = out

        raw = json.dumps(cfg if isinstance(cfg, dict) else {
            "status": status, "issues": res.get("issues", []), "questions": res.get("questions", [])},
            ensure_ascii=False)
        log = {
            "task_id": tid,
            "input_text": prompt,
            "calls": [{
                "called_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "model": MODEL_NAME,
                "raw_output": raw,
            }],
            "validation": {"passed": not errors, "errors": errors},
            "output_file": "eval_outputs/%s.json" % tid,
            "output_sha256": sha256_file(out_path),
        }
        write_json(os.path.join(log_dir, tid + ".json"), log)
        print("[%s] %s -> %s" % (tid, status, "OK" if not errors else "CHECK"))

    print("generated %d outputs in %s" % (len(outputs), eval_dir))


if __name__ == "__main__":
    main()
