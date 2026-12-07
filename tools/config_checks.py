# -*- coding: utf-8 -*-
"""
O4 · 一键小游戏 —— submission_check.py 的配套模块（主办方统一版本，须与 submission_check.py 放在同一目录）

活动配置的提示级检查（config_schema 第 1、3 节），以及两边共用的取值与时间函数。只依赖 Python 3.9+ 标准库。
"""
import math
import re
from datetime import datetime

REWARD_TYPES = ("coupon", "free_shipping", "points", "gift", "product")
RULE_KEYS = {"group_size": 2, "leader_bonus_draws": 0, "share_bonus_draws": 0,
             "checkin_days_required": 1, "invite_required": 1}   # gameplay_rules 标准键及其最小值
TOKEN_RE = re.compile(r"([^.\[\]]+)|\[(\d+)\]")
CURRENCY_RE = re.compile(r"^[A-Z]{3}$")


# ----------------------------------------------------------------------------- 通用取值与时间
def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def nonempty_str(v):
    return isinstance(v, str) and v.strip() != ""


def get_path(obj, path):
    """按 a.b[0].c 形式的路径取值，返回 (是否存在, 值)；只关心值时取 [1]，不存在为 None。"""
    cur = obj
    for key, idx in TOKEN_RE.findall(path):
        if key:
            if not isinstance(cur, dict) or key not in cur:
                return False, None
            cur = cur[key]
        else:
            i = int(idx)
            if not isinstance(cur, list) or i >= len(cur):
                return False, None
            cur = cur[i]
    return True, cur


def parse_iso(s):
    """解析带时区偏移的 ISO 8601 时间；不合法或缺少偏移时返回 None。"""
    if not isinstance(s, str):
        return None
    try:
        dt = datetime.fromisoformat(s[:-1] + "+00:00" if s.endswith("Z") else s)
    except ValueError:
        return None
    return dt if dt.utcoffset() is not None else None


def fmt_offset(td):
    minutes = int(td.total_seconds() // 60)
    sign = "+" if minutes >= 0 else "-"
    return "%s%02d:%02d" % (sign, abs(minutes) // 60, abs(minutes) % 60)


def load_zone(name):
    """返回 ZoneInfo；时区名无效时返回 None；本机没有时区数据库时返回 False（跳过偏移核对）。"""
    try:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones
    except ImportError:
        return False
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return None if available_timezones() else False


# ----------------------------------------------------------------------------- 活动配置（结论均为提示）
def config_problems(cfg):
    """配置本身的问题只影响 AI-02 等评分项，返回 [(提示编号, 说明)]。"""
    groups = [("W-CFG-MIN", min_field_problems(cfg)), ("W-CFG-FIELD", scored_field_problems(cfg)),
              ("W-CFG-TIME", time_problems(cfg.get("time_window"))), ("W-CFG-LOCALE", locale_problems(cfg)),
              ("W-CFG-REWARD", reward_problems(cfg))]
    return [(code, msg) for code, msgs in groups for msg in msgs]


def min_field_problems(cfg):
    """能否导出 checker 最小字段，并满足 config_schema 3.1 节；规则与 checker.py 读取配置时一致。"""
    lim = cfg.get("limits") if isinstance(cfg.get("limits"), dict) else {}
    pud = cfg.get("per_user_draws", lim.get("per_user_draws"))
    puw = cfg.get("per_user_wins", lim.get("per_user_wins"))
    out = []
    if not is_int(pud) or pud < 1:
        out.append("limits.per_user_draws 必须是 >= 1 的整数")
    if puw is not None and (not is_int(puw) or puw < 0):
        out.append("limits.per_user_wins 必须是 >= 0 的整数或 null")
    elif is_int(pud) and is_int(puw) and puw > pud:
        out.append("limits.per_user_wins 不能大于 per_user_draws")
    tiers = cfg.get("tiers")
    if not isinstance(tiers, list) or not tiers:
        return out + ["tiers 必须是非空数组"]
    ids, total = [], 0.0
    for i, t in enumerate(tiers):
        if not isinstance(t, dict):
            out.append("tiers[%d] 必须是对象" % i)
            continue
        if nonempty_str(t.get("prize_id")):
            ids.append(t["prize_id"])
        else:
            out.append("tiers[%d].prize_id 必须是非空字符串" % i)
        p = t.get("probability")
        if is_num(p) and 0 <= p <= 1:
            total += p
        else:
            out.append("tiers[%d].probability 必须是 0 到 1 之间的数" % i)
        if not is_int(t.get("stock_total")) or t["stock_total"] < 0:
            out.append("tiers[%d].stock_total 必须是 >= 0 的整数" % i)
    if len(set(ids)) != len(ids):
        out.append("tiers[].prize_id 必须唯一")
    if total > 1 + 1e-9:
        out.append("各档 probability 之和为 %.4f，不能超过 1" % total)
    return out


def scored_field_problems(cfg):
    """评分脚本读取的字段是否齐全、类型是否正确（config_schema 1.1、1.2 节）。"""
    out = ["%s 必须是非空字符串" % k for k in ("activity_id", "gameplay", "region", "default_locale")
           if not nonempty_str(cfg.get(k))]
    locales = cfg.get("locales")
    if not isinstance(locales, list) or not locales or not all(nonempty_str(x) for x in locales):
        out.append("locales 必须是非空的字符串数组")
    lim = cfg.get("limits")
    if not isinstance(lim, dict):
        out.append("缺少 limits 对象（评测输出要用 limits.per_user_draws 等完整写法）")
    else:
        if "per_user_wins" not in lim:
            out.append("limits.per_user_wins 必须写出，不限时写 null")
        if lim.get("reset_period") not in ("none", "daily"):
            out.append("limits.reset_period 只能是 none 或 daily")
    rules = cfg.get("gameplay_rules")
    if rules is not None and not isinstance(rules, dict):
        out.append("gameplay_rules 必须是对象")
    elif isinstance(rules, dict):
        out += ["gameplay_rules.%s 必须是 >= %d 的整数" % (k, low) for k, low in RULE_KEYS.items()
                if k in rules and (not is_int(rules[k]) or rules[k] < low)]
    return out


def reward_problems(cfg):
    out = []
    tiers = cfg.get("tiers") if isinstance(cfg.get("tiers"), list) else []
    for i, t in enumerate(tiers):
        rw = t.get("reward") if isinstance(t, dict) else None
        if not isinstance(rw, dict) or rw.get("type") not in REWARD_TYPES or not is_num(rw.get("value")):
            out.append("tiers[%d].reward 必须带 type（%s 之一）和数值 value" % (i, " / ".join(REWARD_TYPES)))
        elif rw["type"] in ("coupon", "product") and not (isinstance(rw.get("currency"), str)
                                                          and CURRENCY_RE.match(rw["currency"])):
            out.append("tiers[%d].reward.currency 必须是 3 位大写的 ISO 4217 币种" % i)
    return out


def locale_problems(cfg):
    locales = cfg.get("locales") if isinstance(cfg.get("locales"), list) else []
    out = []
    if nonempty_str(cfg.get("default_locale")) and locales and cfg["default_locale"] not in locales:
        out.append("default_locale %s 不在 locales 中" % cfg["default_locale"])
    used = set(cfg["copy"]) if isinstance(cfg.get("copy"), dict) else set()
    for t in cfg.get("tiers") if isinstance(cfg.get("tiers"), list) else []:
        if isinstance(t, dict) and isinstance(t.get("i18n"), dict):
            used |= set(t["i18n"])
    no_prize_i18n = get_path(cfg, "no_prize.i18n")[1]
    if isinstance(no_prize_i18n, dict):
        used |= set(no_prize_i18n)
    extra = sorted(used - set(x for x in locales if isinstance(x, str)))
    if locales and extra:
        out.append("copy / i18n 中出现了 locales 以外的语言：%s" % "、".join(extra))
    return out


def time_problems(tw):
    """time_window：带偏移的 ISO 8601、start 早于 end、偏移与 IANA 时区当时的实际偏移一致。"""
    if not isinstance(tw, dict):
        return ["缺少 time_window 对象"]
    out = []
    times = [(k, parse_iso(tw.get(k))) for k in ("start", "end")]
    out += ["time_window.%s 必须是带时区偏移的 ISO 8601 时间" % k for k, dt in times if dt is None]
    (_, start), (_, end) = times
    if start and end and start >= end:
        out.append("time_window.start 必须早于 end")
    tz = tw.get("timezone")
    zone = load_zone(tz) if nonempty_str(tz) else None
    if zone is None:
        return out + ["time_window.timezone 必须是有效的 IANA 时区名，如 Asia/Riyadh"]
    if zone is False:   # 本机没有时区数据库（常见于未装 tzdata 的 Windows），跳过偏移核对
        return out
    for k, dt in times:
        if dt is not None and dt.utcoffset() != dt.astimezone(zone).utcoffset():
            out.append("time_window.%s 的偏移 %s 与 %s 当时的实际偏移 %s 不一致" % (
                k, fmt_offset(dt.utcoffset()), tz, fmt_offset(dt.astimezone(zone).utcoffset())))
    return out
