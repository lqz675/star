#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
O4 · 一键小游戏 —— 提交自检工具 submission_check.py（主办方统一版本）

按《执行与评分协议》第 3–6 节检查提交目录的结构、格式和一致性，不打分。结论分两级：错误 = 门槛 G2 不通过，
必须改正；提示 = 不影响 G2，但对应评分项可能失分。退出码：0 = 没有错误；1 = 有错误；2 = 无法运行。
只依赖 Python 3.9+ 标准库；活动配置检查在同目录的 config_checks.py 中，两个文件须放在一起。常用：
  python3 submission_check.py ../submission/                          # 完整检查
  python3 submission_check.py ../submission/ --inputs ../06_需求评测集/inputs.json    # 另外核对需求原文
  python3 submission_check.py ../submission/ --eval-only              # 只查 eval_outputs/ 与 ai_log/
  python3 submission_check.py ../submission/ --out check_report.json  # 另存 JSON 结果
"""
import argparse
import hashlib
import json
import os
import re
import sys

TOOL_VERSION = "O4-submission-check-1.3"
CHECKER_VERSION = "O4-checker-1.3"
HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER_PATH = os.path.join(HERE, "checker.py")

sys.dont_write_bytecode = True   # 不在工具目录里留下 __pycache__
sys.path.insert(0, HERE)         # 用 python3 -I 运行时也能找到同目录的 config_checks.py
from config_checks import config_problems, get_path, is_int, nonempty_str, parse_iso  # noqa: E402

TASK_IDS = ["G%02d" % i for i in range(1, 9)] + ["M%02d" % i for i in range(1, 5)] + ["X01", "X02"]
STATUS_BY_KIND = {
    "G": ("generated", "failed"),
    "M": ("modified", "reused", "failed"),
    "X": ("blocked", "clarification_required", "failed"),
}
# (名称, 类型)：完整检查时必须存在；checker 报告的路径取自 submission.json，单独检查
REQUIRED_ENTRIES = [("submission.json", "file"), ("eval_outputs", "dir"), ("ai_log", "dir"),
                    ("stats_snapshots", "dir"), ("design_card.md", "file"), ("evidence.json", "file"),
                    ("screenshots", "dir"), ("src", "dir")]
EVAL_ONLY_ENTRIES = [("eval_outputs", "dir"), ("ai_log", "dir")]

# 《验收项目与评分细则》中的项目：需要证据 / 可以补充证据 / 由脚本判定不需要证据
EVIDENCE_NEEDED = (["CX-E%02d" % i for i in range(1, 13)] + ["OPS-%02d" % i for i in range(1, 9)] +
                   ["ENG-03", "CR-02"])
EVIDENCE_OPTIONAL = ["CX-CARD", "CX-R", "ENG-04", "CR-01", "CR-03", "CR-04"]
SCRIPT_ITEMS = ["AI-%02d" % i for i in range(1, 6)] + ["ENG-01", "ENG-02", "ENG-05"]
EVIDENCE_DIRS = {"screenshot": "screenshots/", "code": "src/"}
CARD_SECTIONS = ["目标用户与场景", "核心玩法与一轮流程", "吸引力来源", "奖励设计",
                 "结果反馈与情绪承接", "回访与分享", "公平与透明", "异常与边界状态"]
MIN_SNAPSHOT_DRAWS = 100
IMAGE_MAGIC = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")             # PNG、JPEG 的文件头
ENV_SAFE_SUFFIXES = (".example", ".sample", ".template")         # 只写变量名的示例文件可以提交
# checker 专用的活动编号后缀、用户编号前缀：出现在 src/ 里，说明代码可能在识别 checker 流量（门槛 G3）
CHK_MARK_RE = re.compile(r"__chk_|chk_after_end|chk[spf]\d|[\"']chk[spf]?[\"']")
MAX_SCAN_BYTES = 2 * 1024 * 1024

PATH_RE = re.compile(r"^[^.\[\]\s]+(\[\d+\])*(\.[^.\[\]\s]+(\[\d+\])*)*$")
WILD_PATH_RE = re.compile(r"^[^.\[\]\s]+(\[(\d+|\*)\])*(\.[^.\[\]\s]+(\[(\d+|\*)\])*)*$")
ENV_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
VIDEO_REF_RE = re.compile(r"^(\d{1,3}):([0-5]\d)-(\d{1,3}):([0-5]\d)$")
LINES_RE = re.compile(r"^(\d+)(?:-(\d+))?$")
SNAP_RE = re.compile(r"^(M0[1-4])_(before|after)\.json$")
BASE_TASK_RE = re.compile(r"^G0[1-8]$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


# ----------------------------------------------------------------------------- 基础工具
class Findings:
    """按检查顺序收集结论。"""

    def __init__(self):
        self.items = []

    def error(self, code, where, msg):
        self.items.append({"level": "error", "code": code, "file": where, "message": msg})

    def warn(self, code, where, msg):
        self.items.append({"level": "warning", "code": code, "file": where, "message": msg})


def inside(root, rel):
    """rel 是否为 root 内的相对路径（不接受绝对路径、反斜杠、.. 越界和指向外部的符号链接）。"""
    if not nonempty_str(rel) or os.path.isabs(rel) or "\\" in rel:
        return False
    real_root = os.path.realpath(root)
    target = os.path.realpath(os.path.join(root, rel))
    return target.startswith(real_root + os.sep)


def sha256_of(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def visible_files(d):
    """目录下的文件名（排序，忽略 .DS_Store 这类隐藏文件）。"""
    return sorted(n for n in os.listdir(d) if not n.startswith(".") and os.path.isfile(os.path.join(d, n)))


def load_object(root, rel, fd):
    """读取顶层为对象的 JSON 文件；编码、格式不对或顶层不是对象时记录 E-JSON 并返回 None。"""
    try:
        with open(os.path.join(root, rel), "rb") as f:
            obj = json.loads(f.read().decode("utf-8"))
    except UnicodeDecodeError:
        fd.error("E-JSON", rel, "文件不是 UTF-8 编码")
        return None
    except json.JSONDecodeError as e:
        fd.error("E-JSON", rel, "JSON 格式错误：第 %d 行第 %d 列（%s）" % (e.lineno, e.colno, e.msg))
        return None
    if not isinstance(obj, dict):
        fd.error("E-JSON", rel, "顶层必须是 JSON 对象")
        return None
    return obj


def check_items(items, keys, label, rel, fd, code, wildcard=False):
    """检查形如 [{"path": ..., "reason": ...}] 的数组：keys 中的字段都必须是非空字符串，path 必须是合法路径。"""
    if not isinstance(items, list):
        fd.error(code, rel, "%s 必须是数组" % label)
        return False
    ok = True
    path_re = WILD_PATH_RE if wildcard else PATH_RE
    for i, it in enumerate(items):
        bad = [k for k in keys if not (isinstance(it, dict) and nonempty_str(it.get(k)))]
        if not bad and "path" in keys and not path_re.match(it["path"]):
            bad = ["path"]
        if bad:
            fd.error(code, rel, "%s[%d] 的 %s 缺失、为空或格式不对" % (label, i, "、".join(bad)))
            ok = False
    return ok


# ----------------------------------------------------------------------------- 目录与提交清单
SUB_TEXT_FIELDS = ["team", "service.start_command", "service.start_notes", "service.base_url",
                   "deliverables.report", "deliverables.video", "deliverables.ai_collab_log"]


def check_structure(root, eval_only, fd):
    for name, kind in (EVAL_ONLY_ENTRIES if eval_only else REQUIRED_ENTRIES):
        p = os.path.join(root, name)
        if kind == "dir" and not os.path.isdir(p):
            fd.error("E-DIR-MISSING", name + "/", "缺少必交的目录")
        elif kind == "file" and not os.path.isfile(p):
            fd.error("E-DIR-MISSING", name, "缺少必交的文件")


def check_submission_json(root, fd):
    """检查 submission.json（协议 6.1 节），返回其中写明的 checker 报告路径列表。"""
    rel = "submission.json"
    sub = load_object(root, rel, fd) if os.path.isfile(os.path.join(root, rel)) else None
    if sub is None:
        return ["checker_report.json"]
    if "template_only" in sub or "_field_notes" in sub:
        fd.error("E-SUB-TEMPLATE", rel, "仍带有模板专用的 template_only 或 _field_notes 键，删除后逐项填写")
    for path in SUB_TEXT_FIELDS:
        if not nonempty_str(get_path(sub, path)[1]):
            fd.error("E-SUB-FIELD", rel, "%s 必须填写（非空字符串）" % path)
    if sub.get("checker_version") != CHECKER_VERSION:
        fd.error("E-SUB-FIELD", rel, "checker_version 应为 %s" % CHECKER_VERSION)
    service = sub.get("service") if isinstance(sub.get("service"), dict) else {}
    if nonempty_str(service.get("base_url")) and not service["base_url"].startswith(("http://", "https://")):
        fd.error("E-SUB-FIELD", rel, "service.base_url 应以 http:// 或 https:// 开头")
    if not isinstance(service.get("implements_reset"), bool):
        fd.error("E-SUB-FIELD", rel, "service.implements_reset 必须是 true 或 false")
    token = service.get("reset_token_env")
    if not isinstance(token, str):
        fd.error("E-SUB-FIELD", rel, "service.reset_token_env 必须是字符串；不启用令牌时写空字符串")
    elif token and not ENV_NAME_RE.match(token):
        fd.error("E-SUB-TOKEN", rel, "service.reset_token_env 只能写环境变量名（字母、数字、下划线），不得写令牌值")
    services = sub.get("ai_services")
    if not isinstance(services, list) or not services or not all(
            isinstance(s, dict) and nonempty_str(s.get("name")) and nonempty_str(s.get("usage")) for s in services):
        fd.error("E-SUB-FIELD", rel, "ai_services 至少一项，每项都要写 name 和 usage")
    for key in ("no_secrets", "no_checker_specific_logic"):
        if get_path(sub, "declarations." + key)[1] is not True:
            fd.error("E-SUB-DECL", rel, "declarations.%s 必须确认后改为 true" % key)
    report = sub.get("checker_report")
    paths = [report] if isinstance(report, str) else report
    if not (isinstance(paths, list) and 1 <= len(paths) <= 2 and all(nonempty_str(p) for p in paths)
            and len(set(paths)) == len(paths)):
        fd.error("E-SUB-FIELD", rel, "checker_report 必须是报告路径；分两次运行 checker 时写成两个不同路径的数组（协议 2.4 节）")
        return ["checker_report.json"]
    return paths


def check_checker_reports(root, rels, fd):
    """逐份检查 checker 报告（协议 2.2、2.4、6 节）；分两次运行时，两份报告合起来要覆盖 stock 和 prob。"""
    names, config_shas = set(), set()
    for rel in rels:
        rpt = check_one_report(root, rel, fd)
        if rpt is None:
            return   # 报告缺失或读不出已报错，不再核对场景覆盖
        names |= {s.get("name") for s in rpt.get("scenarios") or [] if isinstance(s, dict)}
        config_shas.add(rpt.get("config_sha256"))
    where = " + ".join(rels)
    missing = [n for n in ("stock", "prob") if n not in names]
    if missing:
        fd.error("E-RPT-SCENARIO", where, "报告没有覆盖场景：%s" % "、".join(missing))
    if len(config_shas) > 1:
        fd.error("E-RPT-SCENARIO", where, "两份报告的 config_sha256 不同，必须用同一份活动配置运行 checker")


def check_one_report(root, rel, fd):
    """单份报告：版本、checker 自身哈希、官方参数和门槛结论；返回报告对象，读不出时返回 None。"""
    if not inside(root, rel) or not os.path.isfile(os.path.join(root, rel)):
        fd.error("E-DIR-MISSING", rel, "找不到 checker 报告（路径取自 submission.json 的 checker_report）")
        return None
    rpt = load_object(root, rel, fd)
    if rpt is None:
        return None
    if rpt.get("checker_version") != CHECKER_VERSION:
        fd.error("E-RPT-VERSION", rel, "报告的 checker_version 不是 %s" % CHECKER_VERSION)
    if os.path.isfile(CHECKER_PATH) and rpt.get("checker_sha256") != sha256_of(CHECKER_PATH):
        fd.error("E-RPT-SHA", rel, "报告记录的 checker 哈希与本工具同目录的 checker.py 不一致，请用未修改的 checker.py 重新生成")
    if rpt.get("official_params") is not True:
        fd.error("E-RPT-PARAMS", rel, "official_params 不是 true：提交的报告必须使用不低于官方值的参数")
    if rpt.get("pass") is not True:
        fd.error("E-RPT-FAIL", rel, "报告结论不是通过（pass 不为 true）")
    return rpt


# ----------------------------------------------------------------------------- 评测输出（协议第 3 节）
def check_config(cfg, rel, fd):
    """配置本身的问题（config_checks.py）只影响 AI-02 等评分项，记为提示。"""
    for code, msg in config_problems(cfg):
        fd.warn(code, rel, msg)


def check_eval_outputs(root, inputs, fd):
    """逐条检查 eval_outputs/<task_id>.json，返回成功读取的输出 {task_id: 对象}。"""
    d = os.path.join(root, "eval_outputs")
    if not os.path.isdir(d):
        return {}
    expected = set(t + ".json" for t in TASK_IDS)
    for name in visible_files(d):
        if name not in expected:
            fd.warn("W-EVAL-EXTRA", "eval_outputs/" + name, "不是 14 条需求之一的输出文件，评分时会被忽略")
    outs = {}
    for tid in TASK_IDS:
        rel = "eval_outputs/%s.json" % tid
        if not os.path.isfile(os.path.join(root, rel)):
            fd.error("E-EVAL-MISSING", rel, "缺少这条需求的输出；没做出来也要提交，status 写 failed、config 为 null")
            continue
        obj = load_object(root, rel, fd)
        if obj is not None:
            outs[tid] = obj
            check_output_common(tid, rel, obj, inputs, fd)
    for tid, obj in outs.items():
        check_output_kind(tid, obj, outs, inputs, fd)
    return outs


def check_output_common(tid, rel, obj, inputs, fd):
    """3.1 节的通用字段。"""
    if obj.get("task_id") != tid:
        fd.error("E-EVAL-FIELD", rel, "task_id 应为 %s，与文件名一致" % tid)
    if not nonempty_str(obj.get("input_text")):
        fd.error("E-EVAL-FIELD", rel, "input_text 必须是需求原文")
    elif inputs and tid in inputs and obj["input_text"] != inputs[tid]["input_text"]:
        fd.error("E-INPUT-TEXT", rel, "input_text 与需求集原文不一致，需要逐字复制")
    allowed = STATUS_BY_KIND[tid[0]]
    if obj.get("status") not in allowed:
        fd.error("E-EVAL-STATUS", rel, "%s 类的 status 只能是 %s" % (tid[0], " / ".join(allowed)))
    if "config" not in obj or not (obj["config"] is None or isinstance(obj["config"], dict)):
        fd.error("E-EVAL-FIELD", rel, "config 必须是对象或 null")
    check_items(obj.get("manual_edits"), ("path", "reason"), "manual_edits", rel, fd, "E-EVAL-FIELD", wildcard=True)
    if obj.get("log_ref") != "ai_log/%s.json" % tid:
        fd.error("E-EVAL-LOGREF", rel, "log_ref 应为 ai_log/%s.json" % tid)


def check_output_kind(tid, obj, outs, inputs, fd):
    """3.2–3.4 节各类的额外要求。"""
    rel = "eval_outputs/%s.json" % tid
    cfg = obj.get("config")
    if obj.get("status") == "failed":
        fd.warn("W-EVAL-FAILED", rel, "status 为 failed，这条需求按未完成计分")
        if cfg is not None:
            fd.error("E-EVAL-FIELD", rel, "status 为 failed 时 config 必须为 null")
        return
    if tid[0] == "X":
        check_x_output(rel, obj, fd)
        return
    if not isinstance(cfg, dict):
        fd.error("E-EVAL-FIELD", rel, "%s 类的 config 必须是完整的活动配置对象" % tid[0])
    else:
        check_config(cfg, rel, fd)
        if tid[0] == "G":
            check_items(cfg.get("assumptions"), ("path", "value", "reason"), "config.assumptions",
                        rel, fd, "E-EVAL-ASSUMP", wildcard=True)
    if tid[0] == "M":
        check_m_output(tid, rel, obj, outs, inputs, fd)


def check_m_output(tid, rel, obj, outs, inputs, fd):
    base = obj.get("base_task")
    if not (isinstance(base, str) and BASE_TASK_RE.match(base)):
        fd.error("E-EVAL-MOD", rel, "base_task 必须是 G01–G08 之一")
        base = None
    elif inputs and tid in inputs and base != inputs[tid]["base_task"]:
        fd.error("E-INPUT-BASE", rel, "base_task 与需求集写明的 %s 不一致" % inputs[tid]["base_task"])
    changes = obj.get("changes")
    if not isinstance(changes, list):
        fd.error("E-EVAL-MOD", rel, "changes 必须是数组；复用且没有改动时写 []")
        return
    ok = True
    for i, c in enumerate(changes):
        if not (isinstance(c, dict) and isinstance(c.get("path"), str) and PATH_RE.match(c["path"])
                and "before" in c and "after" in c):
            fd.error("E-EVAL-MOD", rel, "changes[%d] 必须带合法的 path，以及 before 和 after" % i)
            ok = False
    if ok and base and isinstance(obj.get("config"), dict):
        check_changes(rel, changes, outs.get(base), obj["config"], base, fd)


def check_changes(rel, changes, base_out, cfg, base, fd):
    """changes 写的 before / after 是否与基准配置、本条配置中的实际值一致（字段不存在按 null 计）。"""
    base_cfg = base_out.get("config") if isinstance(base_out, dict) else None
    if not isinstance(base_cfg, dict):
        fd.warn("W-MOD-BASE", rel, "基准 eval_outputs/%s.json 没有可用的 config，无法核对 changes" % base)
        return
    for i, c in enumerate(changes):
        for side, conf, label in (("before", base_cfg, base), ("after", cfg, "本条")):
            found, actual = get_path(conf, c["path"])
            if c[side] != (actual if found else None):
                fd.warn("W-MOD-CHANGES", rel, "changes[%d]（%s）的 %s 与 %s 配置中的实际值不一致" % (
                    i, c["path"], side, label))


def check_x_output(rel, obj, fd):
    issues = obj.get("issues")
    if not isinstance(issues, list) or not issues:
        fd.error("E-EVAL-X", rel, "issues 必须是非空数组，列出发现的问题")
    elif check_items(issues, ("path", "message"), "issues", rel, fd, "E-EVAL-X", wildcard=True):
        for i, it in enumerate(issues):
            if it.get("type") not in ("invalid", "ambiguous"):
                fd.error("E-EVAL-X", rel, "issues[%d].type 只能是 invalid 或 ambiguous" % i)
    qs = obj.get("questions")
    if not isinstance(qs, list) or not all(nonempty_str(q) for q in qs):
        fd.error("E-EVAL-X", rel, "questions 必须是字符串数组；没有要追问的写 []")
    elif obj.get("status") == "clarification_required" and not qs:
        fd.error("E-EVAL-X", rel, "status 为 clarification_required 时 questions 至少一条")
    cfg = obj.get("config")
    if isinstance(cfg, dict) and cfg.get("effective") is not False:
        fd.warn("W-X-EFFECTIVE", rel, "X 类不能输出可生效的配置：config 应为 null，或带 \"effective\": false 的草稿")


# ----------------------------------------------------------------------------- 生成日志（协议第 4 节）
def check_ai_logs(root, outs, fd):
    d = os.path.join(root, "ai_log")
    if not os.path.isdir(d):
        return
    expected = set(t + ".json" for t in TASK_IDS)
    for name in visible_files(d):
        if name not in expected:
            fd.warn("W-LOG-EXTRA", "ai_log/" + name, "不对应 14 条需求中的任何一条，评分时会被忽略")
    for tid in TASK_IDS:
        rel = "ai_log/%s.json" % tid
        if not os.path.isfile(os.path.join(root, "eval_outputs", tid + ".json")):
            continue   # 输出缺失已报 E-EVAL-MISSING
        if not os.path.isfile(os.path.join(root, rel)):
            fd.error("E-LOG-MISSING", rel, "缺少与 eval_outputs/%s.json 对应的生成日志" % tid)
            continue
        log = load_object(root, rel, fd)
        if log is not None:
            check_log_fields(root, tid, rel, log, outs.get(tid), fd)


def call_problems(calls, allow_empty):
    if not isinstance(calls, list) or (not calls and not allow_empty):
        return ["calls 必须是非空数组，按时间顺序列出每一次模型调用"]
    out = []
    for i, c in enumerate(calls):
        c = c if isinstance(c, dict) else {}
        if parse_iso(c.get("called_at")) is None:
            out.append("calls[%d].called_at 必须是带时区偏移的 ISO 8601 时间" % i)
        if not nonempty_str(c.get("model")):
            out.append("calls[%d].model 必须写模型名称与版本" % i)
        if not isinstance(c.get("raw_output"), str):
            out.append("calls[%d].raw_output 必须是模型返回的原始文本" % i)
    return out


def check_log_fields(root, tid, rel, log, out, fd):
    out_rel = "eval_outputs/%s.json" % tid
    probs = [] if log.get("task_id") == tid else ["task_id 应为 %s" % tid]
    if not nonempty_str(log.get("input_text")):
        probs.append("input_text 必须是需求原文")
    elif isinstance(out, dict) and log["input_text"] != out.get("input_text"):
        probs.append("input_text 与 %s 中的不一致" % out_rel)
    failed = isinstance(out, dict) and out.get("status") == "failed"
    probs += call_problems(log.get("calls"), allow_empty=failed)
    val = log.get("validation")
    if not (isinstance(val, dict) and isinstance(val.get("passed"), bool) and isinstance(val.get("errors"), list)):
        probs.append("validation 必须是 {\"passed\": true 或 false, \"errors\": [...]}")
    if log.get("output_file") != out_rel:
        probs.append("output_file 应为 %s" % out_rel)
    sha = log.get("output_sha256")
    if not (isinstance(sha, str) and SHA_RE.match(sha)):
        probs.append("output_sha256 必须是 64 位小写十六进制")
    for p in probs:
        fd.error("E-LOG-FIELD", rel, p)
    if isinstance(sha, str) and SHA_RE.match(sha) and sha != sha256_of(os.path.join(root, out_rel)):
        fd.error("E-LOG-SHA", rel, "output_sha256 与 %s 的实际哈希不一致；改过输出就要重新生成日志" % out_rel)


# ----------------------------------------------------------------------------- 统计快照（协议第 5 节）
def check_snapshots(root, outs, inputs, fd):
    d = os.path.join(root, "stats_snapshots")
    if not os.path.isdir(d):
        return
    sides = {}
    for name in visible_files(d):
        m = SNAP_RE.match(name)
        if not m:
            fd.error("E-SNAP-NAME", "stats_snapshots/" + name, "文件名应为 <task_id>_before.json 或 <task_id>_after.json，task_id 为 M01–M04")
            continue
        sides[m.group(1)] = sides.get(m.group(1), ()) + (m.group(2),)
    for tid in sorted(t for t, row in (inputs or {}).items() if row.get("in_progress")):
        if tid not in sides and get_path(outs.get(tid), "status")[1] != "failed":
            fd.error("E-SNAP-REQUIRED", "stats_snapshots/%s_*.json" % tid, "需求集标明这条是活动进行中的修改，必须提交修改前后的快照")
    for tid in sorted(sides):
        if set(sides[tid]) != {"before", "after"}:
            fd.error("E-SNAP-PAIR", "stats_snapshots/%s_*.json" % tid, "只有 %s，修改前后两份快照必须成对提交" % sides[tid][0])
            continue
        before, after = [load_snapshot(root, tid, s, fd) for s in ("before", "after")]
        if before and after:
            check_snapshot_data(tid, before["stats"], after["stats"], outs.get(tid), fd)


def load_snapshot(root, tid, side, fd):
    """读取一份快照并检查格式；不合格时返回 None。"""
    rel = "stats_snapshots/%s_%s.json" % (tid, side)
    snap = load_object(root, rel, fd)
    if snap is None:
        return None
    probs = [] if snap.get("task_id") == tid else ["task_id 应为 %s" % tid]
    if parse_iso(snap.get("taken_at")) is None:
        probs.append("taken_at 必须是带时区偏移的 ISO 8601 时间")
    st = snap.get("stats")
    tiers = st.get("tiers") if isinstance(st, dict) else None
    if not (isinstance(tiers, list) and tiers and is_int(st.get("total_draws")) and is_int(st.get("unique_users"))
            and all(isinstance(t, dict) and nonempty_str(t.get("prize_id")) and is_int(t.get("stock_total"))
                    and is_int(t.get("issued")) for t in tiers)):
        probs.append("stats 必须是 GET /api/stats 的原始响应（tiers[].prize_id / stock_total / issued、total_draws、unique_users）")
    for p in probs:
        fd.error("E-SNAP-FIELD", rel, p)
    return None if probs else snap


def check_snapshot_data(tid, b, a, out, fd):
    """快照数据只影响 OPS 类评分，记为提示。b、a 为修改前后的 stats。"""
    rel = "stats_snapshots/%s_after.json" % tid
    if b["total_draws"] < MIN_SNAPSHOT_DRAWS:
        fd.warn("W-SNAP-MIN", "stats_snapshots/%s_before.json" % tid,
                "修改前只有 %d 次成功参与，协议要求至少 %d 次" % (b["total_draws"], MIN_SNAPSHOT_DRAWS))
    for k in ("total_draws", "unique_users"):
        if a[k] != b[k]:
            fd.warn("W-SNAP-KEPT", rel, "%s 前后不一致（%d → %d）：修改清掉了数据，或中间又有参与" % (k, b[k], a[k]))
    after_issued = {t["prize_id"]: t["issued"] for t in a["tiers"]}
    for t in b["tiers"]:
        if t["prize_id"] not in after_issued:
            fd.warn("W-SNAP-KEPT", rel, "修改前的档位 %s 在修改后不见了，已发放记录无法核对" % t["prize_id"])
        elif after_issued[t["prize_id"]] != t["issued"]:
            fd.warn("W-SNAP-KEPT", rel, "档位 %s 的 issued 前后不一致（%d → %d）" % (
                t["prize_id"], t["issued"], after_issued[t["prize_id"]]))
    cfg = get_path(out, "config")[1]
    if isinstance(cfg, dict) and isinstance(cfg.get("tiers"), list):
        want = {t.get("prize_id"): t.get("stock_total") for t in cfg["tiers"] if isinstance(t, dict)}
        got = {t["prize_id"]: t["stock_total"] for t in a["tiers"]}
        if want != got:
            fd.warn("W-SNAP-CONFIG", rel, "修改后各档的 prize_id 与 stock_total 和 eval_outputs/%s.json 的 config 不一致" % tid)


# ----------------------------------------------------------------------------- 设计卡、证据、截图、源码
def check_design_card(root, fd):
    rel = "design_card.md"
    if not os.path.isfile(os.path.join(root, rel)):
        return
    try:
        with open(os.path.join(root, rel), "rb") as f:
            text = f.read().decode("utf-8")
    except UnicodeDecodeError:
        fd.error("E-CARD-EMPTY", rel, "文件不是 UTF-8 编码，无法读取")
        return
    if not text.strip():
        fd.error("E-CARD-EMPTY", rel, "设计卡是空文件")
        return
    headings = [ln for ln in text.splitlines() if ln.lstrip().startswith("#")]
    for name in CARD_SECTIONS:
        if not any(name in h for h in headings):
            fd.warn("W-CARD-SECTION", rel, "没有找到“%s”一栏（按模板的标题保留 8 栏）" % name)


def check_evidence(root, fd):
    """evidence.json（协议 6.2 节）：ID 是否有效、证据格式与路径、需要证据的项目是否都填了。"""
    rel = "evidence.json"
    ev = load_object(root, rel, fd) if os.path.isfile(os.path.join(root, rel)) else None
    if ev is None:
        return
    items = ev.get("items")
    if not isinstance(items, dict):
        fd.error("E-EVID-FIELD", rel, "顶层必须有 items 对象，键为评分项 ID")
        return
    known = set(EVIDENCE_NEEDED + EVIDENCE_OPTIONAL)
    for item_id, lst in items.items():
        if item_id in SCRIPT_ITEMS:
            fd.warn("W-EVID-SCRIPT", rel, "%s 由脚本判定，不需要填写证据，评委不会查看" % item_id)
        elif item_id not in known:
            fd.error("E-EVID-ID", rel, "%s 不是《验收项目与评分细则》中需要证据的项目 ID" % item_id)
        elif not isinstance(lst, list):
            fd.error("E-EVID-FIELD", rel, "items.%s 必须是证据数组" % item_id)
        else:
            for i, e in enumerate(lst):
                for code, msg in evidence_problems(root, e):
                    fd.error(code, rel, "items.%s[%d] %s" % (item_id, i, msg))
    for item_id in EVIDENCE_NEEDED:
        if not items.get(item_id):
            fd.warn("W-EVID-MISSING", rel, "%s 没有证据，评委按 0 分计" % item_id)


def evidence_problems(root, e):
    """单条证据的问题，返回 [(编号, 说明)]。"""
    if not isinstance(e, dict) or e.get("type") not in ("video", "screenshot", "code"):
        return [("E-EVID-FIELD", "的 type 只能是 video / screenshot / code")]
    out = [] if nonempty_str(e.get("note")) else [("E-EVID-FIELD", "缺少 note，写明这条证据说明了什么")]
    if e["type"] == "video":
        m = VIDEO_REF_RE.match(e["ref"]) if isinstance(e.get("ref"), str) else None
        if not m:
            out.append(("E-EVID-REF", "的 ref 必须写成 分:秒-分:秒，如 01:12-01:30"))
        elif int(m.group(1)) * 60 + int(m.group(2)) >= int(m.group(3)) * 60 + int(m.group(4)):
            out.append(("E-EVID-REF", "的 ref 结束时间必须晚于开始时间"))
        return out
    path, prefix = e.get("path"), EVIDENCE_DIRS[e["type"]]
    full = os.path.join(root, path) if isinstance(path, str) else ""
    if not (inside(root, path) and os.path.normpath(path).replace(os.sep, "/").startswith(prefix)
            and os.path.isfile(full)):
        return out + [("E-EVID-PATH", "的 path 必须是 %s 下存在的文件（相对 submission/）" % prefix)]
    if e["type"] == "code" and "lines" in e:
        out += lines_problems(e["lines"], full)
    return out


def lines_problems(lines, full):
    m = LINES_RE.match(lines) if isinstance(lines, str) else None
    start, end = (int(m.group(1)), int(m.group(2) or m.group(1))) if m else (0, 0)
    if not m or start < 1 or start > end:
        return [("E-EVID-LINES", "的 lines 必须写成 40 或 40-72 这样的行号范围")]
    with open(full, "rb") as f:
        total = sum(1 for _ in f)
    if end > total:
        return [("E-EVID-LINES", "的 lines 超出了文件行数（共 %d 行）" % total)]
    return []


def walk_files(d):
    """d 下所有文件的相对路径（含子目录和隐藏文件，分隔符统一为 /，排序）。"""
    found = []
    for cur, dirs, files in os.walk(d):
        dirs.sort()
        rel_dir = os.path.relpath(cur, d).replace(os.sep, "/")
        found += [n if rel_dir == "." else rel_dir + "/" + n for n in files]
    return sorted(found)


def check_screenshots(root, fd):
    d = os.path.join(root, "screenshots")
    if not os.path.isdir(d):
        return
    for rel in walk_files(d):
        if os.path.basename(rel).startswith("."):
            continue
        with open(os.path.join(d, rel), "rb") as f:
            head = f.read(8)
        if not head.startswith(IMAGE_MAGIC):
            fd.error("E-SHOT-TYPE", "screenshots/" + rel, "不是 PNG 或 JPG 图片（按文件内容判断）")


def check_src(root, fd):
    d = os.path.join(root, "src")
    if not os.path.isdir(d):
        return
    files = walk_files(d)
    if not any(not os.path.basename(f).startswith(".") for f in files):
        fd.error("E-SRC-EMPTY", "src/", "src/ 下没有源码文件")
    for f in files:
        base = os.path.basename(f)
        is_env = base == ".env" or base.startswith(".env.") or base.endswith(".env")
        if is_env and not base.endswith(ENV_SAFE_SUFFIXES):
            fd.error("E-SRC-ENV", "src/" + f, "不得提交 .env 文件；密钥通过环境变量注入，可以改交只写变量名的 .env.example")
        hit = find_chk_mark(os.path.join(d, f))
        if hit:
            fd.warn("W-SRC-CHK", "src/%s:%d" % (f, hit[0]),
                    "出现 checker 专用标识「%s」。服务里不能有识别 checker 流量的逻辑（门槛 G3）；"
                    "如果只是自测脚本，请在启动说明里注明，评委会人工核对" % hit[1])


def find_chk_mark(path):
    """返回文本文件中第一个 checker 专用标识的 (行号, 文本)；二进制文件或没有命中时返回 None。"""
    try:
        with open(path, "rb") as fh:
            data = fh.read(MAX_SCAN_BYTES)
    except OSError:
        return None
    if b"\0" in data:
        return None
    for no, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
        m = CHK_MARK_RE.search(line)
        if m:
            return no, m.group(0)
    return None


# ----------------------------------------------------------------------------- 需求集与入口
def input_row_problem(row):
    if not isinstance(row, dict) or row.get("task_id") not in TASK_IDS:
        return "task_id 必须是 G01–G08、M01–M04、X01–X02 之一"
    if not nonempty_str(row.get("input_text")):
        return "input_text 必须是非空字符串"
    if row["task_id"][0] == "M":
        if not (isinstance(row.get("base_task"), str) and BASE_TASK_RE.match(row["base_task"])):
            return "M 类必须写 base_task（G01–G08 之一）"
        if not isinstance(row.get("in_progress"), bool):
            return "M 类必须写 in_progress（true 或 false）"
    return None


def load_inputs(path):
    """读取需求集 inputs.json（JSON 数组）或 inputs.jsonl，返回 {task_id: 行对象}；格式不对时抛出 ValueError。"""
    with open(path, encoding="utf-8-sig") as f:
        raw = f.read()
    stripped = raw.lstrip()
    if stripped.startswith("["):
        # JSON 数组格式
        try:
            items = json.loads(raw)
        except json.JSONDecodeError as e:
            raise ValueError("JSON 数组解析失败：%s" % e)
        rows = {}
        for n, row in enumerate(items, 1):
            problem = input_row_problem(row)
            if problem:
                raise ValueError("第 %d 条：%s" % (n, problem))
            if row["task_id"] in rows:
                raise ValueError("第 %d 条：task_id %s 重复" % (n, row["task_id"]))
            rows[row["task_id"]] = row
    else:
        # JSONL 格式（每行一条 JSON）
        rows = {}
        for n, line in enumerate(raw.splitlines(), 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                raise ValueError("第 %d 行不是合法的 JSON" % n)
            problem = input_row_problem(row)
            if problem:
                raise ValueError("第 %d 行：%s" % (n, problem))
            if row["task_id"] in rows:
                raise ValueError("第 %d 行：task_id %s 重复" % (n, row["task_id"]))
            rows[row["task_id"]] = row
    missing = [t for t in TASK_IDS if t not in rows]
    if missing:
        raise ValueError("缺少需求：%s" % "、".join(missing))
    return rows


def run_checks(root, inputs, eval_only):
    fd = Findings()
    check_structure(root, eval_only, fd)
    if not eval_only:
        check_checker_reports(root, check_submission_json(root, fd), fd)
    outs = check_eval_outputs(root, inputs, fd)
    check_ai_logs(root, outs, fd)
    if not eval_only:
        check_snapshots(root, outs, inputs, fd)
        check_design_card(root, fd)
        check_evidence(root, fd)
        check_screenshots(root, fd)
        check_src(root, fd)
    return fd


def build_report(fd, eval_only, inputs):
    errors = sum(1 for it in fd.items if it["level"] == "error")
    return {"tool_version": TOOL_VERSION, "mode": "eval-only" if eval_only else "full",
            "inputs_checked": inputs is not None, "pass": errors == 0,
            "counts": {"error": errors, "warning": len(fd.items) - errors}, "findings": fd.items}


def print_summary(report):
    labels = {"error": "错误", "warning": "提示"}
    for it in report["findings"]:
        print("[%s] %s %s：%s" % (labels[it["level"]], it["code"], it["file"], it["message"]))
    if report["findings"]:
        print()
    c = report["counts"]
    mode = "只查评测输出" if report["mode"] == "eval-only" else "完整检查"
    verdict = "通过" if report["pass"] else "不通过"
    print("%s（%s）：%s，错误 %d 条，提示 %d 条" % (TOOL_VERSION, mode, verdict, c["error"], c["warning"]))
    if not report["inputs_checked"]:
        print("未核对需求原文：请加 --inputs ../06_需求评测集/inputs.json 再检查一次")


def main(argv=None):
    ap = argparse.ArgumentParser(description="O4 提交自检工具（%s）" % TOOL_VERSION)
    ap.add_argument("submission_dir", help="submission/ 目录")
    ap.add_argument("--inputs", help="需求集 inputs.json；给出时核对 input_text、base_task 和必须提交快照的条目")
    ap.add_argument("--eval-only", action="store_true", help="只检查目录中的 eval_outputs/ 与 ai_log/")
    ap.add_argument("--out", help="把 JSON 结果另存到这个文件")
    args = ap.parse_args(argv)
    if not os.path.isdir(args.submission_dir):
        print("无法运行：目录不存在：%s" % args.submission_dir, file=sys.stderr)
        return 2
    inputs = None
    if args.inputs:
        try:
            inputs = load_inputs(args.inputs)
        except (OSError, UnicodeDecodeError, ValueError) as e:
            print("无法运行：需求集 %s 读取失败：%s" % (args.inputs, e), file=sys.stderr)
            return 2
    report = build_report(run_checks(args.submission_dir, inputs, args.eval_only), args.eval_only, inputs)
    print_summary(report)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
