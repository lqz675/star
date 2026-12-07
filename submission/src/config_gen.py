# -*- coding: utf-8 -*-
"""O4 Starwish - prompt to activity configuration generator.

The generator is deterministic and runs offline.  It parses a Chinese
one-sentence brief into the scored O4 configuration slots, fills missing
values with documented defaults, and validates the result.  An optional
OpenAI-compatible endpoint can be plugged in by the caller, but the shipped
submission uses the offline path so that the service keeps working without
network access or API keys.
"""
import copy
import json
import re
from datetime import datetime, timedelta

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover - Python 3.9 always has zoneinfo
    ZoneInfo = None

YEAR = 2026

SITES = {
    "AE": {"name": "阿联酋站", "currency": "AED", "main": "ar", "locales": ["ar", "en"], "tz": "Asia/Dubai", "aliases": ["阿联酋"]},
    "AU": {"name": "澳大利亚站", "currency": "AUD", "main": "en", "locales": ["en"], "tz": "Australia/Sydney", "aliases": ["澳大利亚", "澳洲"]},
    "BR": {"name": "巴西站", "currency": "BRL", "main": "pt-BR", "locales": ["pt-BR"], "tz": "America/Sao_Paulo", "aliases": ["巴西"]},
    "CA": {"name": "加拿大站", "currency": "CAD", "main": "en", "locales": ["en", "fr"], "tz": "America/Toronto", "aliases": ["加拿大"]},
    "DE": {"name": "德国站", "currency": "EUR", "main": "de", "locales": ["de"], "tz": "Europe/Berlin", "aliases": ["德国"]},
    "ES": {"name": "西班牙站", "currency": "EUR", "main": "es", "locales": ["es"], "tz": "Europe/Madrid", "aliases": ["西班牙"]},
    "FR": {"name": "法国站", "currency": "EUR", "main": "fr", "locales": ["fr"], "tz": "Europe/Paris", "aliases": ["法国"]},
    "GB": {"name": "英国站", "currency": "GBP", "main": "en", "locales": ["en"], "tz": "Europe/London", "aliases": ["英国", "UK"]},
    "ID": {"name": "印度尼西亚站", "currency": "IDR", "main": "id", "locales": ["id"], "tz": "Asia/Jakarta", "aliases": ["印尼", "印度尼西亚"]},
    "IE": {"name": "爱尔兰站", "currency": "EUR", "main": "en", "locales": ["en"], "tz": "Europe/Dublin", "aliases": ["爱尔兰"]},
    "IN": {"name": "印度站", "currency": "INR", "main": "hi", "locales": ["hi", "en"], "tz": "Asia/Kolkata", "aliases": ["印度"]},
    "IT": {"name": "意大利站", "currency": "EUR", "main": "it", "locales": ["it"], "tz": "Europe/Rome", "aliases": ["意大利"]},
    "JP": {"name": "日本站", "currency": "JPY", "main": "ja", "locales": ["ja"], "tz": "Asia/Tokyo", "aliases": ["日本"]},
    "KR": {"name": "韩国站", "currency": "KRW", "main": "ko", "locales": ["ko"], "tz": "Asia/Seoul", "aliases": ["韩国"]},
    "MENA": {"name": "中东与北非站", "currency": "USD", "main": "ar", "locales": ["ar", "en", "fr"], "tz": "Asia/Riyadh", "aliases": ["中东与北非", "中东北非", "中东", "MENA"]},
    "MX": {"name": "墨西哥站", "currency": "MXN", "main": "es-MX", "locales": ["es-MX"], "tz": "America/Mexico_City", "aliases": ["墨西哥"]},
    "NL": {"name": "荷兰站", "currency": "EUR", "main": "nl", "locales": ["nl"], "tz": "Europe/Amsterdam", "aliases": ["荷兰"]},
    "PL": {"name": "波兰站", "currency": "PLN", "main": "pl", "locales": ["pl"], "tz": "Europe/Warsaw", "aliases": ["波兰"]},
    "SA": {"name": "沙特阿拉伯站", "currency": "SAR", "main": "ar", "locales": ["ar", "en"], "tz": "Asia/Riyadh", "aliases": ["沙特阿拉伯", "沙特", "KSA"]},
    "SE": {"name": "瑞典站", "currency": "SEK", "main": "sv", "locales": ["sv"], "tz": "Europe/Stockholm", "aliases": ["瑞典"]},
    "SG": {"name": "新加坡站", "currency": "SGD", "main": "en", "locales": ["en"], "tz": "Asia/Singapore", "aliases": ["新加坡"]},
    "TH": {"name": "泰国站", "currency": "THB", "main": "th", "locales": ["th"], "tz": "Asia/Bangkok", "aliases": ["泰国"]},
    "US": {"name": "美国站", "currency": "USD", "main": "en", "locales": ["en"], "tz": "America/New_York", "aliases": ["美国", "美利坚"]},
}

for _code, _meta in SITES.items():
    _meta["code"] = _code

LANG_KEYWORDS = [
    ("阿拉伯语", "ar"), ("英语", "en"), ("英文", "en"), ("中文", "zh-CN"), ("汉语", "zh-CN"),
    ("法语", "fr"), ("德语", "de"), ("葡萄牙语", "pt-BR"), ("日语", "ja"), ("韩语", "ko"),
    ("西班牙语", "es-MX"), ("意大利语", "it"), ("荷兰语", "nl"), ("波兰语", "pl"),
    ("瑞典语", "sv"), ("泰语", "th"), ("印尼语", "id"), ("印度尼西亚语", "id"), ("印地语", "hi"),
]

GAMEPLAY_KEYWORDS = [
    ("转盘", "wheel"), ("刮刮卡", "scratch"), ("刮卡", "scratch"), ("签到", "checkin"),
    ("拼团", "group_buy"), ("导购测试", "quiz"), ("测试", "quiz"), ("导购", "quiz"),
    ("盲盒", "mystery_box"), ("倒数日历", "calendar"), ("日历", "calendar"), ("助力", "assist"),
]

GAMEPLAY_NAMES = {
    "wheel": "幸运转盘", "scratch": "刮刮卡", "checkin": "连续签到", "group_buy": "三人拼团",
    "quiz": "穿搭测试", "mystery_box": "惊喜盲盒", "calendar": "倒数日历", "assist": "好友助力",
}
GAMEPLAY_JA = {
    "wheel": "大当たりルーレット", "scratch": "スクラッチカード", "checkin": "連続チェックイン",
    "group_buy": "3人グループ購入", "quiz": "コーデ診断", "mystery_box": "サプライズボックス",
    "calendar": "アドベントカレンダー", "assist": "友達サポート",
}
GAMEPLAY_CTA = {
    "wheel": "转一下", "scratch": "刮开涂层", "checkin": "签到", "group_buy": "发起拼团",
    "quiz": "开始测试", "mystery_box": "开盒", "calendar": "打开今日格子", "assist": "邀请好友",
}
GAMEPLAY_EN = {
    "wheel": "Lucky Wheel", "scratch": "Scratch Card", "checkin": "7-Day Check-in",
    "group_buy": "Group Buy", "quiz": "Style Quiz", "mystery_box": "Mystery Box",
    "calendar": "Advent Calendar", "assist": "Friend Assist",
}
GAMEPLAY_CTA_EN = {
    "wheel": "Spin", "scratch": "Scratch", "checkin": "Check in", "group_buy": "Start a group",
    "quiz": "Start quiz", "mystery_box": "Open box", "calendar": "Open today", "assist": "Invite friends",
}
GAMEPLAY_CTA_PT = {
    "wheel": "Girar", "scratch": "Raspar", "checkin": "Fazer check-in", "group_buy": "Criar grupo",
    "quiz": "Começar teste", "mystery_box": "Abrir caixa", "calendar": "Abrir hoje", "assist": "Convidar amigos",
}
GAMEPLAY_CTA_ES = {
    "wheel": "Girar", "scratch": "Raspar", "checkin": "Registrarme", "group_buy": "Crear grupo",
    "quiz": "Empezar test", "mystery_box": "Abrir caja", "calendar": "Abrir hoy", "assist": "Invitar amigos",
}

CITY_TIMEZONES = [
    ("纽约", "America/New_York"), ("圣保罗", "America/Sao_Paulo"), ("悉尼", "Australia/Sydney"),
    ("都柏林", "Europe/Dublin"), ("东京", "Asia/Tokyo"), ("伦敦", "Europe/London"),
    ("巴黎", "Europe/Paris"), ("柏林", "Europe/Berlin"), ("利雅得", "Asia/Riyadh"),
    ("迪拜", "Asia/Dubai"), ("新加坡", "Asia/Singapore"), ("墨西哥城", "America/Mexico_City"),
    ("多伦多", "America/Toronto"), ("洛杉矶", "America/Los_Angeles"), ("首尔", "Asia/Seoul"),
    ("曼谷", "Asia/Bangkok"), ("雅加达", "Asia/Jakarta"), ("孟买", "Asia/Kolkata"),
    ("罗马", "Europe/Rome"), ("马德里", "Europe/Madrid"), ("阿姆斯特丹", "Europe/Amsterdam"),
    ("华沙", "Europe/Warsaw"), ("斯德哥尔摩", "Europe/Stockholm"), ("奥克兰", "Pacific/Auckland"),
]

CURRENCY_KEYWORDS = [
    ("沙特里亚尔", "SAR"), ("巴西雷亚尔", "BRL"), ("新加坡元", "SGD"), ("墨西哥比索", "MXN"),
    ("美元", "USD"), ("美金", "USD"), ("澳元", "AUD"), ("英镑", "GBP"), ("日元", "JPY"),
    ("欧元", "EUR"), ("比索", "MXN"), ("里亚尔", "SAR"), ("韩元", "KRW"), ("卢比", "INR"),
    ("泰铢", "THB"), ("印尼盾", "IDR"), ("瑞典克朗", "SEK"), ("波兰兹罗提", "PLN"),
    ("加元", "CAD"), ("迪拉姆", "AED"),
]

CURRENCY_ZH = {
    "AED": "迪拉姆", "AUD": "澳元", "BRL": "雷亚尔", "CAD": "加元", "EUR": "欧元",
    "GBP": "英镑", "IDR": "印尼盾", "INR": "卢比", "JPY": "日元", "KRW": "韩元",
    "MXN": "比索", "PLN": "兹罗提", "SAR": "里亚尔", "SEK": "克朗", "SGD": "新元",
    "THB": "泰铢", "USD": "美元",
}

NODE_DATES = {
    "黑五": (11, 27, 11, 30), "双11": (11, 11, 11, 11), "双十一": (11, 11, 11, 11),
    "双12": (12, 12, 12, 12), "双十二": (12, 12, 12, 12), "新年倒计时": (12, 26, 12, 31),
    "年末大促": (12, 1, 12, 12), "周年庆": (12, 1, 12, 7), "会员日": (12, 8, 12, 10),
    "返校季": (8, 10, 8, 20), "年中清仓": (6, 15, 6, 21),
}

FALLBACK_OFFSETS = {
    "Asia/Riyadh": 3, "Asia/Dubai": 4, "Asia/Tokyo": 9, "Asia/Seoul": 9, "Asia/Singapore": 8,
    "Asia/Bangkok": 7, "Asia/Jakarta": 7, "Asia/Kolkata": 5.5, "Australia/Sydney": 10,
    "America/New_York": -5, "America/Toronto": -5, "America/Sao_Paulo": -3,
    "America/Mexico_City": -6, "Europe/London": 0, "Europe/Dublin": 0, "Europe/Paris": 1,
    "Europe/Berlin": 1, "Europe/Madrid": 1, "Europe/Rome": 1, "Europe/Amsterdam": 1,
    "Europe/Warsaw": 1, "Europe/Stockholm": 1,
}


# --------------------------------------------------------------------------- text helpers
def norm(text):
    text = (text or "").strip()
    table = str.maketrans({"：": ":", "，": ",", "。": ".", "；": ";", "（": "(", "）": ")",
                           "％": "%", "－": "-", "—": "-", "～": "~", "／": "/"})
    return text.translate(table)


def has(text, *words):
    return any(w in text for w in words)


def cn_number(s):
    if s is None:
        return None
    if re.fullmatch(r"\d+", str(s)):
        return int(s)
    digits = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
              "六": 6, "七": 7, "八": 8, "九": 9}
    s = str(s)
    if s == "十":
        return 10
    if "十" in s:
        left, right = s.split("十", 1)
        return (digits.get(left, 1) if left else 1) * 10 + (digits.get(right, 0) if right else 0)
    return digits.get(s)


def mask_words(text, words):
    out = text
    for word in sorted(set(words), key=len, reverse=True):
        out = out.replace(word, "　" * len(word))
    return out


def detect_sites(text):
    masked = mask_words(text, [w for w, _ in LANG_KEYWORDS])
    spans = []
    found = []
    pairs = []
    for code, meta in SITES.items():
        for alias in [meta["name"]] + meta["aliases"]:
            pairs.append((alias, code))
    for alias, code in sorted(pairs, key=lambda x: len(x[0]), reverse=True):
        start = 0
        while True:
            i = masked.find(alias, start)
            if i < 0:
                break
            span = (i, i + len(alias))
            if not any(span[0] < s[1] and span[1] > s[0] for s in spans):
                spans.append(span)
                found.append((i, code))
            start = i + 1
    seen = []
    for _, code in sorted(found):
        if code not in seen:
            seen.append(code)
    return seen


def detect_languages(text):
    found = []
    for word, code in sorted(LANG_KEYWORDS, key=lambda x: len(x[0]), reverse=True):
        i = text.find(word)
        if i >= 0:
            found.append((i, code))
    out = []
    for _, code in sorted(found):
        if code not in out:
            out.append(code)
    return out


def detect_gameplay(text):
    best = None
    for word, value in GAMEPLAY_KEYWORDS:
        i = text.find(word)
        if i >= 0 and (best is None or i < best[0]):
            best = (i, value)
    return best[1] if best else None


def detect_node(text):
    for word in sorted(NODE_DATES, key=len, reverse=True):
        if word in text:
            return word
    return None


def detect_timezone(text):
    for city, tz in sorted(CITY_TIMEZONES, key=lambda x: len(x[0]), reverse=True):
        if city in text:
            return tz, True
    for tz in set(meta["tz"] for meta in SITES.values()):
        if tz in text:
            return tz, True
    return None, False


def detect_currency(text):
    for word, cur in sorted(CURRENCY_KEYWORDS, key=lambda x: len(x[0]), reverse=True):
        if word in text:
            return cur
    return None


def tz_offset_hours(tz_name, when):
    if ZoneInfo is not None:
        try:
            offset = when.replace(tzinfo=ZoneInfo(tz_name)).utcoffset()
            if offset is not None:
                return offset.total_seconds() / 3600.0
        except Exception:
            pass
    return FALLBACK_OFFSETS.get(tz_name, 0)


def iso_local(y, mo, d, hh, mi, ss, tz_name):
    when = datetime(y, mo, d, hh, mi, ss)
    hours = tz_offset_hours(tz_name, when)
    sign = "+" if hours >= 0 else "-"
    abs_h = abs(hours)
    whole = int(abs_h)
    minutes = int(round((abs_h - whole) * 60))
    return "%04d-%02d-%02dT%02d:%02d:%02d%s%02d:%02d" % (y, mo, d, hh, mi, ss, sign, whole, minutes)


def parse_date_range(text):
    m = re.search(r"(?:(\d{4})\s*年)?\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日(?:\s*(?:零点|0点))?\s*(?:到|至|~|-)\s*(?:(\d{1,2})\s*月\s*)?(\d{1,2})\s*日", text)
    if m:
        year = int(m.group(1)) if m.group(1) else YEAR
        m1, d1 = int(m.group(2)), int(m.group(3))
        m2 = int(m.group(4)) if m.group(4) else m1
        d2 = int(m.group(5))
        end_year = year + 1 if (m2, d2) < (m1, d1) else year
        return (year, m1, d1, end_year, m2, d2)
    m = re.search(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日", text)
    if m:
        m1, d1 = int(m.group(1)), int(m.group(2))
        return (YEAR, m1, d1, YEAR, m1, d1)
    return None


def build_time_window(text, site_tz):
    tz_name, tz_explicit = detect_timezone(text)
    if not tz_name:
        tz_name = site_tz
    dates = parse_date_range(text)
    node = detect_node(text)
    dates_explicit = bool(dates)
    if dates:
        y1, m1, d1, y2, m2, d2 = dates
    elif node:
        y1 = y2 = YEAR
        m1, d1, m2, d2 = NODE_DATES[node]
    else:
        y1 = y2 = YEAR
        m1, d1, m2, d2 = 12, 1, 12, 7
    start = iso_local(y1, m1, d1, 0, 0, 0, tz_name)
    end = iso_local(y2, m2, d2, 23, 59, 59, tz_name)
    return {"start": start, "end": end, "timezone": tz_name}, tz_explicit, dates_explicit, node


# --------------------------------------------------------------------------- parsing
def parse_draws(text):
    m = re.search(r"每人(?:整场|每天|每日|活动期间)?\s*(?:最多|只能|仅能|限)?\s*(?:可以|可)?\s*(?:抽|刮|开|参与|玩|获得)?\s*(\d+)\s*(?:次|个)", text)
    draws = int(m.group(1)) if m else None
    reset_explicit = True
    if has(text, "每天", "每日", "按天"):
        reset = "daily"
    elif has(text, "整场", "活动期间", "整个活动"):
        reset = "none"
    else:
        reset, reset_explicit = "none", False
    return draws, reset, reset_explicit


def parse_wins(text):
    if has(text, "不限中奖", "中奖次数不限", "不限次数中奖"):
        return None, True
    m = re.search(r"最多中(?:奖)?\s*(\d+)\s*次", text)
    if m:
        return int(m.group(1)), True
    m = re.search(r"中奖(?:次数)?(?:上限|最多)?\s*(?:为|不超过)?\s*(\d+)\s*次", text)
    if m:
        return int(m.group(1)), True
    return None, False


def parse_rules(text):
    rules = {}
    explicit = set()
    m = re.search(r"(\d+|[一二两三四五六七八九十]+)\s*人(?:成团|拼团)", text)
    if m:
        n = cn_number(m.group(1))
        if n and n >= 2:
            rules["group_size"] = n
            explicit.add("group_size")
    if has(text, "团长") and has(text, "多", "额外"):
        m = re.search(r"团长[^,.;。]*?多\s*(\d+|[一二两三四五六七八九十]+)\s*次", text)
        rules["leader_bonus_draws"] = cn_number(m.group(1)) if m else 1
        explicit.add("leader_bonus_draws")
    if "分享" in text and has(text, "抽", "机会", "次数"):
        m = re.search(r"分享[^,.;。]*?(?:额外|再|多)?\s*(?:抽|获得|赠)?\s*(\d+)?\s*次", text)
        n = int(m.group(1)) if (m and m.group(1)) else 1
        rules["share_bonus_draws"] = n
        explicit.add("share_bonus_draws")
    m = re.search(r"连续签到\s*(\d+|[一二两三四五六七八九十]+)\s*(?:天|晚)", text)
    if m:
        rules["checkin_days_required"] = cn_number(m.group(1))
        explicit.add("checkin_days_required")
    m = re.search(r"邀请(?:满)?\s*(\d+|[一二两三四五六七八九十]+)\s*个好友", text)
    if m:
        rules["invite_required"] = cn_number(m.group(1))
        explicit.add("invite_required")
    m = re.search(r"答完\s*(\d+)\s*道", text)
    if m:
        rules["quiz_questions"] = int(m.group(1))
    return rules, explicit


def split_prize_segments(clause):
    chunks = []
    for part in re.split(r"[、;；]", clause):
        for sub in re.split(r"[,，]", part):
            sub = sub.strip(" :：")
            if not sub:
                continue
            if chunks and not reward_kind(sub) and re.search(r"(?:共|库存)?\s*\d+\s*(?:份|张|个|件)", sub):
                chunks[-1] = chunks[-1] + "，" + sub
            else:
                chunks.append(sub)
    return chunks


def reward_kind(seg):
    if "免邮" in seg:
        return "free_shipping"
    if "积分" in seg:
        return "points"
    if has(seg, "元购", "到手价", "指定商品"):
        return "product"
    if "券" in seg or detect_currency(seg):
        return "coupon"
    if has(seg, "礼品", "礼物"):
        return "gift"
    return None


PRIZE_MARKERS = ("奖品", "头奖", "大奖", "奖项", "特等奖", "一等奖", "二等奖", "三等奖", "四等奖")


def has_prize_clause(text):
    """True when the brief talks about prizes at all (even if we cannot parse them)."""
    return any(w in text for w in PRIZE_MARKERS)


def parse_prizes(text, site, gameplay):
    starts = [i for i in (text.find(w) for w in PRIZE_MARKERS) if i >= 0]
    if not starts:
        return []
    start = min(starts)
    ends = [text.find(w, start + 1) for w in ("每人", "活动", "时间", "语言", "文案", "玩法")]
    ends = [i for i in ends if i > start]
    end = min(ends) if ends else len(text)
    clause = text[start:end]
    tiers = []
    for seg in split_prize_segments(clause):
        kind = reward_kind(seg)
        if not kind:
            continue
        value = None
        currency = None
        if kind == "coupon":
            m = re.search(r"(\d+(?:\.\d+)?)", seg)
            value = float(m.group(1)) if m else 0
            currency = detect_currency(seg) or site["currency"]
        elif kind == "product":
            m = re.search(r"(\d+(?:\.\d+)?)\s*元购", seg) or re.search(r"到手价\s*(\d+(?:\.\d+)?)", seg)
            value = float(m.group(1)) if m else 1
            currency = detect_currency(seg) or site["currency"]
        elif kind == "points":
            m = re.search(r"积分\s*(\d+(?:\.\d+)?)", seg) or re.search(r"(\d+(?:\.\d+)?)\s*积分", seg)
            value = float(m.group(1)) if m else 0
        elif kind == "free_shipping":
            value = 1
        else:
            value = 1
        stock = None
        m = re.search(r"(?:共\s*)?(\d+)\s*(?:份|张|个|件)", seg)
        if m:
            stock = int(m.group(1))
        tiers.append({"kind": kind, "value": int(value) if float(value).is_integer() else value,
                      "currency": currency, "stock": stock, "source": seg})
    return tiers


def assign_probabilities(n, text):
    pcts = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*%", text)]
    if len(pcts) >= n and n > 0:
        values = [p / 100.0 for p in pcts[:n]]
        if all(0 <= p <= 1 for p in values) and sum(values) <= 1.0000001:
            return values, True
    table = {1: [0.05], 2: [0.02, 0.10], 3: [0.01, 0.05, 0.20], 4: [0.01, 0.05, 0.20, 0.30]}
    return table.get(n, [max(0.001, 0.30 / max(1, n))] * n), False


def default_stocks(n):
    return {1: [300], 2: [100, 1000], 3: [50, 300, 1500], 4: [20, 150, 800, 3000]}.get(
        n, [50 * (i + 1) for i in range(n)])


# --------------------------------------------------------------------------- naming / copy
def title_for(locale, site, node, gameplay):
    site_name = site.get("code") or site["name"]
    if locale.startswith("zh"):
        return "%s · %s" % (site["name"], GAMEPLAY_NAMES.get(gameplay, "互动活动"))
    if locale.startswith("ar"):
        return "عجلة الحظ · %s" % site_name if gameplay == "wheel" else "%s · لعبة تفاعلية" % site_name
    if locale.startswith("ja"):
        return "%s · %s" % (site_name, GAMEPLAY_JA.get(gameplay, "キャンペーン"))
    if locale.startswith("pt"):
        return "%s · Roleta da Sorte" % site_name if gameplay == "wheel" else "%s · Campanha" % site_name
    if locale.startswith("es"):
        return "%s · Ruleta de la Suerte" % site_name if gameplay == "wheel" else "%s · Campaña" % site_name
    return "%s Store · %s" % (site_name, GAMEPLAY_EN.get(gameplay, "Campaign"))


def reward_name(locale, tier):
    kind, value, cur = tier["reward"]["type"], tier["reward"]["value"], tier["reward"].get("currency", "")
    if locale.startswith("zh"):
        if kind == "free_shipping":
            return "免邮"
        if kind == "points":
            return "%s 积分" % value
        if kind == "product":
            return "%s 元购" % value
        if kind == "gift":
            return "小礼品"
        return "%s %s券" % (value, CURRENCY_ZH.get(cur, cur))
    if kind == "free_shipping":
        names = {"ar": "شحن مجاني", "ja": "送料無料", "pt-BR": "Frete grátis", "es-MX": "Envío gratis"}
        return names.get(locale, names.get(locale.split("-")[0], "Free shipping"))
    if kind == "points":
        names = {"ar": "%s نقطة", "ja": "%sポイント", "pt-BR": "%s pontos", "es-MX": "%s puntos"}
        return names.get(locale, names.get(locale.split("-")[0], "%s points")) % value
    if kind == "product":
        names = {"ar": "منتج بـ %s", "ja": "%s円で指定商品", "pt-BR": "Produto por %s", "es-MX": "Producto por %s"}
        return names.get(locale, names.get(locale.split("-")[0], "Product at %s")) % value
    if kind == "gift":
        return {"ar": "هدية", "ja": "プチギフト", "pt-BR": "Brinde", "es-MX": "Regalo"}.get(locale, "Gift")
    names = {"ar": "قسيمة %s %s", "ja": "%s %sクーポン", "pt-BR": "Cupom de %s %s", "es-MX": "Cupón de %s %s"}
    label = names.get(locale, names.get(locale.split("-")[0], "%s %s coupon"))
    return label % (value, cur)


def chance_word(n, singular, plural):
    return singular if n == 1 else plural


def build_copy(cfg, node, site, gameplay):
    draws = cfg["limits"]["per_user_draws"]
    reset = cfg["limits"]["reset_period"]
    copy_out = {}
    for locale in cfg["locales"]:
        if locale.startswith("ar"):
            copy_out[locale] = {
                "title": title_for(locale, site, node, gameplay),
                "subtitle": "لديك %d محاولات" % draws,
                "cta": "ابدأ الآن",
                "rules": "%d محاولات لكل مستخدم، %s. النتائج حسب المخزون والاحتمالات المعلنة." % (
                    draws, "يوميًا" if reset == "daily" else "طوال الحملة"),
            }
        elif locale.startswith("ja"):
            copy_out[locale] = {
                "title": title_for(locale, site, node, gameplay),
                "subtitle": "チャンスは%d回" % draws,
                "cta": "スタート",
                "rules": "1人%d回まで。%s。結果は在庫と公開確率に基づきます。" % (
                    draws, "毎日リセット" if reset == "daily" else "期間中1回まで"),
            }
        elif locale.startswith("pt"):
            copy_out[locale] = {
                "title": title_for(locale, site, node, gameplay),
                "subtitle": "Você tem %d %s" % (draws, chance_word(draws, "chance", "chances")),
                "cta": GAMEPLAY_CTA_PT.get(gameplay, "Começar"),
                "rules": "%d %s por pessoa. %s. Resultados conforme estoque e probabilidades publicadas." % (
                    draws, chance_word(draws, "chance", "chances"),
                    "Renova todos os dias" if reset == "daily" else "Válido durante toda a campanha"),
            }
        elif locale.startswith("es"):
            copy_out[locale] = {
                "title": title_for(locale, site, node, gameplay),
                "subtitle": "Tienes %d %s" % (draws, chance_word(draws, "oportunidad", "oportunidades")),
                "cta": GAMEPLAY_CTA_ES.get(gameplay, "Empezar"),
                "rules": "%d %s por persona. %s. Resultados según stock y probabilidades publicadas." % (
                    draws, chance_word(draws, "oportunidad", "oportunidades"),
                    "Se renueva cada día" if reset == "daily" else "Válido durante toda la campaña"),
            }
        elif locale.startswith("zh"):
            copy_out[locale] = {
                "title": title_for(locale, site, node, gameplay),
                "subtitle": "你有 %d 次机会" % draws,
                "cta": GAMEPLAY_CTA.get(gameplay, "开始"),
                "rules": "每人 %d 次机会，%s；结果以服务器返回的公示概率与实时库存为准。" % (
                    draws, "每天 0 点刷新" if reset == "daily" else "整场累计"),
            }
        else:
            copy_out[locale] = {
                "title": title_for(locale, site, node, gameplay),
                "subtitle": "You have %d %s" % (draws, chance_word(draws, "chance", "chances")),
                "cta": GAMEPLAY_CTA_EN.get(gameplay, "Start"),
                "rules": "%d %s per user. %s. Results are based on published odds and stock." % (
                    draws, chance_word(draws, "chance", "chances"),
                    "Resets daily" if reset == "daily" else "Valid for the whole campaign"),
            }
    return copy_out


NO_PRIZE_TEXT = {
    "ar": "ليست هذه المرة - أمنيتك في الطريق.",
    "ja": "今回ははずれです。また明日お待ちしています。",
    "pt": "Não foi desta vez - seu desejo continua a caminho.",
    "es": "No fue esta vez - tu deseo sigue en camino.",
    "zh": "这次没中，明天再来看看。",
}


def no_prize_text(locale):
    return NO_PRIZE_TEXT.get(locale, NO_PRIZE_TEXT.get(
        locale.split("-")[0], "Not this time - your wish is still on its way."))


def build_theme(text, cfg, site):
    primary, secondary, background = "#101a3a", "#ffd479", "#070b1d"
    style = "starry-night"
    if has(text, "稳重"):
        primary, secondary, background, style = "#1F3A34", "#C9A227", "#F5F0E6", "calm-luxury"
    elif has(text, "热烈", "红"):
        primary, secondary, background, style = "#8B1E2D", "#FFB347", "#FFF3E0", "festive-warm"
    elif has(text, "明亮"):
        primary, secondary, background, style = "#126B8A", "#FFD166", "#F7FBFF", "bright-clean"
    elif has(text, "金色", "暖调"):
        primary, secondary, background, style = "#3B2A1A", "#F2C14E", "#FFF8EC", "golden-warm"
    return {"style": style, "primary": primary, "secondary": secondary, "background": background,
            "text": "#FFFFFF" if background.startswith("#0") else "#1B1B1B",
            "rtl": "ar" in cfg["locales"], "motifs": ["star", "sparkle"], "font_hint": "system-ui"}


# --------------------------------------------------------------------------- assumptions
def fmt_probs(tiers):
    return " / ".join(("%.2f" % t["probability"]).rstrip("0").rstrip(".") for t in tiers)


def fmt_stocks(tiers):
    return " / ".join(str(t["stock_total"]) for t in tiers)


def build_assumptions(cfg, meta):
    entries = []
    tz = cfg["time_window"]["timezone"]
    if not meta.get("dates_explicit"):
        entries.append({"path": "time_window",
                        "value": "%s 至 %s（%s）" % (cfg["time_window"]["start"][:10], cfg["time_window"]["end"][:10], tz),
                        "reason": "需求没有给出完整日期，按站点大促档期补全"})
    elif not meta.get("timezone_explicit"):
        entries.append({"path": "time_window.timezone", "value": tz,
                        "reason": "需求没有指定城市或时区，采用站点默认时区"})
    if not meta.get("reset_explicit"):
        entries.append({"path": "limits.reset_period", "value": cfg["limits"]["reset_period"],
                        "reason": "需求没有说明次数是否每天重置，按整场活动累计处理"})
    if not meta.get("wins_explicit"):
        value = "null" if cfg["limits"]["per_user_wins"] is None else str(cfg["limits"]["per_user_wins"])
        entries.append({"path": "limits.per_user_wins", "value": value,
                        "reason": "需求没有给出中奖次数上限，默认不额外限制"})
    if not meta.get("prob_explicit"):
        entries.append({"path": "tiers[*].probability", "value": fmt_probs(cfg["tiers"]),
                        "reason": "需求没有给出各档概率，按档位价值递减配置，未中奖概率为 %.2f" % (
                            1 - sum(t["probability"] for t in cfg["tiers"]))})
    missing = meta.get("missing_stock", [])
    if missing:
        if len(missing) == len(cfg["tiers"]):
            entries.append({"path": "tiers[*].stock_total", "value": fmt_stocks(cfg["tiers"]),
                            "reason": "需求没有给出各档库存，按概率与预计参与量估算"})
        else:
            for i in missing:
                entries.append({"path": "tiers[%d].stock_total" % i, "value": str(cfg["tiers"][i]["stock_total"]),
                                "reason": "需求没有给出该档库存，按概率与预计参与量估算"})
    for i in meta.get("missing_reward", []):
        t = cfg["tiers"][i]
        entries.append({"path": "tiers[%d].reward" % i,
                        "value": "%s %s" % (t["reward"]["type"], t["reward"]["value"]),
                        "reason": "需求没有点名该档奖品，由系统补全"})
    if len(cfg["locales"]) > 1 and not meta.get("default_explicit"):
        entries.append({"path": "default_locale", "value": cfg["default_locale"],
                        "reason": "需求列出了多种语言但没有指定默认语言，采用站点主语言"})
    if meta.get("default_prize"):
        for i, t in enumerate(cfg["tiers"]):
            reward = t["reward"]
            shown = ("%s %s" % (reward["value"], reward["currency"])) if reward.get("currency") else (
                "%s %s" % (reward["type"], reward["value"]))
            entries.append({"path": "tiers[%d].reward" % i, "value": shown,
                            "reason": "需求没有给出奖品档位，由系统按站点常用档位补全"})
    return entries


def refresh_assumption_values(entries, cfg):
    out = copy.deepcopy(entries)
    for e in out:
        p = e.get("path", "")
        if p == "tiers[*].probability":
            e["value"] = fmt_probs(cfg["tiers"])
        elif p == "tiers[*].stock_total":
            e["value"] = fmt_stocks(cfg["tiers"])
        elif re.match(r"tiers\[\d+\]\.stock_total$", p):
            i = int(re.search(r"\[(\d+)\]", p).group(1))
            if i < len(cfg["tiers"]):
                e["value"] = str(cfg["tiers"][i]["stock_total"])
        elif p == "limits.per_user_wins":
            e["value"] = "null" if cfg["limits"]["per_user_wins"] is None else str(cfg["limits"]["per_user_wins"])
        elif p == "limits.reset_period":
            e["value"] = cfg["limits"]["reset_period"]
        elif p == "default_locale":
            e["value"] = cfg["default_locale"]
        elif p == "time_window":
            e["value"] = "%s 至 %s（%s）" % (cfg["time_window"]["start"][:10], cfg["time_window"]["end"][:10], cfg["time_window"]["timezone"])
        elif p == "time_window.timezone":
            e["value"] = cfg["time_window"]["timezone"]
    return out


# --------------------------------------------------------------------------- config assembly
def tier_id(index, reward):
    kind = reward["type"]
    if kind == "free_shipping":
        return "T%d_FREESHIP" % (index + 1)
    if kind == "points":
        return "T%d_POINTS_%s" % (index + 1, str(reward["value"]).replace(".0", ""))
    if kind == "coupon":
        return "T%d_COUPON_%s" % (index + 1, str(reward["value"]).replace(".0", ""))
    if kind == "product":
        return "T%d_PRODUCT_%s" % (index + 1, str(reward["value"]).replace(".0", ""))
    return "T%d_GIFT" % (index + 1)


def build_tiers(raw_tiers, site, locales):
    defaults = default_stocks(len(raw_tiers))
    probs, prob_explicit = assign_probabilities(len(raw_tiers), "")
    missing_stock = []
    missing_reward = []
    tiers = []
    for i, raw in enumerate(raw_tiers):
        kind = raw["kind"]
        reward = {"type": kind, "value": raw["value"]}
        if kind in ("coupon", "product"):
            reward["currency"] = raw.get("currency") or site["currency"]
        stock = raw.get("stock")
        if stock is None:
            stock = defaults[i] if i < len(defaults) else 100
            missing_stock.append(i)
        tiers.append({
            "prize_id": tier_id(i, reward),
            "probability": probs[i],
            "stock_total": int(stock),
            "reward": reward,
            "i18n": {loc: {"name": reward_name(loc, {"reward": reward})} for loc in locales},
            "display": {"color": ["#FFD479", "#8FD3FF", "#B7F7C8", "#FFB4C8"][i % 4],
                        "icon": ["star", "ticket", "truck", "coin", "gift"][i % 5]},
        })
    return tiers, prob_explicit, missing_stock, missing_reward


def default_raw_tiers(site):
    return [
        {"kind": "coupon", "value": 10, "currency": site["currency"], "stock": None, "source": "default"},
        {"kind": "free_shipping", "value": 1, "currency": None, "stock": None, "source": "default"},
        {"kind": "points", "value": 100, "currency": None, "stock": None, "source": "default"},
    ]


def slug(text):
    text = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return text or "campaign"


def assemble(prompt, site, gameplay, locales, default_locale, window, draws, wins,
             reset, rules, raw_tiers, node, meta):
    prob_explicit = meta.get("prob_explicit", False)
    if prob_explicit:
        probs = meta["probs"]
        for i, t in enumerate(raw_tiers):
            t["probability"] = probs[i] if i < len(probs) else 0.0
    tiers, _, missing_stock, missing_reward = build_tiers(raw_tiers, site, locales)
    if prob_explicit:
        probs = meta["probs"]
        for i, t in enumerate(tiers):
            t["probability"] = probs[i] if i < len(probs) else 0.0
    cfg = {
        "schema_version": "o4-starwish-1.0",
        "activity_id": "%s_%s_%s_%d" % (site["name"].replace("站", ""), gameplay, node or "promo", YEAR),
        "source_prompt": prompt,
        "gameplay": gameplay,
        "region": meta["region"],
        "locales": locales,
        "default_locale": default_locale,
        "time_window": window,
        "limits": {"per_user_draws": draws, "per_user_wins": wins, "reset_period": reset},
        "tiers": tiers,
        "gameplay_rules": rules,
        "assumptions": [],
        "copy": {},
        "theme": {},
        "no_prize": {"i18n": {loc: {"text": no_prize_text(loc)} for loc in locales}},
        "compliance": {"show_probabilities": True, "terms_url": ""},
        "ai": {"generated_by": "o4-config-gen 1.0", "editable_fields": ["tiers", "limits", "copy", "theme", "time_window"]},
    }
    cfg["assumptions"] = build_assumptions(cfg, meta)
    cfg["copy"] = build_copy(cfg, node, site, gameplay)
    cfg["theme"] = build_theme(prompt, cfg, site)
    return cfg


def generate_from_prompt(prompt):
    text = norm(prompt)
    sites = detect_sites(text)
    languages = detect_languages(text)
    gameplay = detect_gameplay(text)
    node = detect_node(text)
    currency = detect_currency(text)
    pcts = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*%", text)]
    if len(pcts) >= 2 and sum(pcts) > 100.0001:
        return {"status": "blocked", "config": None, "issues": [{
            "path": "tiers[*].probability", "type": "invalid",
            "message": "各档中奖率之和为 %s = %g%%，超过 100%%，无法执行" % (
                " + ".join("%g%%" % p for p in pcts), sum(pcts))}],
            "questions": [], "meta": {}}
    if len(sites) > 1:
        names = "、".join(SITES[s]["name"] for s in sites)
        return {"status": "clarification_required", "config": None, "issues": [
            {"path": "region", "type": "ambiguous", "message": "一条活动只能对应一个站点，需求同时提到了 %s" % names},
            {"path": "time_window.timezone", "type": "ambiguous", "message": "两个站点的默认时区不同，需要确认以哪个站点为准"},
            {"path": "tiers[*].reward.currency", "type": "ambiguous", "message": "两个站点的币种不同，需要确认奖品币种与面值"}],
            "questions": ["要拆成两个站点活动分别生成吗？", "如果只做一个站点，请指定站点代码。", "奖品面值是否按各站点币种分别设置？"],
            "meta": {}}
    if not sites:
        return {"status": "clarification_required", "config": None,
                "issues": [{"path": "region", "type": "ambiguous", "message": "没有识别出活动站点"}],
                "questions": ["请指定活动站点（例如：新加坡站、美国站）。"], "meta": {}}
    if not gameplay:
        return {"status": "clarification_required", "config": None,
                "issues": [{"path": "gameplay", "type": "ambiguous", "message": "没有识别出玩法类型"}],
                "questions": ["请指定玩法（转盘、签到、拼团、盲盒、好友助力等）。"], "meta": {}}
    site = SITES[sites[0]]
    if not languages:
        languages = [site["main"]]
    default_locale = site["main"] if site["main"] in languages else languages[0]
    default_explicit = has(text, "默认") or len(languages) == 1
    draws, reset, reset_explicit = parse_draws(text)
    if draws is None:
        draws = 1
    wins, wins_explicit = parse_wins(text)
    rules, rules_explicit = parse_rules(text)
    window, tz_explicit, dates_explicit, node = build_time_window(text, site["tz"])
    raw_tiers = parse_prizes(text, site, gameplay)
    default_prize = False
    if not raw_tiers:
        if has_prize_clause(text):
            return {"status": "clarification_required", "config": None,
                    "issues": [{"path": "tiers", "type": "ambiguous",
                                "message": "识别到了奖品描述，但没有解析出可用的奖品档位"}],
                    "questions": ["请说明每档奖品的类型与数量，例如“头奖 50 美元券 100 张、二等奖免邮 500 张”。"],
                    "meta": {}}
        raw_tiers = default_raw_tiers(site)
        default_prize = True
    probs, prob_explicit = assign_probabilities(len(raw_tiers), text)
    meta = {"region": sites[0], "tz_explicit": tz_explicit, "dates_explicit": dates_explicit,
            "reset_explicit": reset_explicit, "wins_explicit": wins_explicit,
            "default_explicit": default_explicit, "prob_explicit": prob_explicit,
            "probs": probs, "missing_stock": [], "missing_reward": [],
            "default_prize": default_prize, "timezone_explicit": tz_explicit}
    cfg = assemble(prompt, site, gameplay, languages, default_locale, window, draws, wins,
                   reset, rules, raw_tiers, node, meta)
    missing_stock = [i for i, t in enumerate(cfg["tiers"]) if i < len(raw_tiers) and raw_tiers[i].get("stock") is None]
    meta["missing_stock"] = missing_stock
    cfg["assumptions"] = build_assumptions(cfg, meta)
    errors = validate_config(cfg)
    return {"status": "generated", "config": cfg, "issues": [], "questions": [],
            "changes": [], "errors": errors, "meta": meta}


# --------------------------------------------------------------------------- modification / reuse
def diff_configs(base, new):
    changes = []

    def walk(a, b, path):
        if type(a) is not type(b):
            changes.append({"path": path, "before": a, "after": b})
            return
        if isinstance(a, dict):
            keys = sorted(set(a) | set(b))
            for k in keys:
                p = k if not path else path + "." + k
                if k not in a:
                    changes.append({"path": p, "before": None, "after": b[k]})
                elif k not in b:
                    changes.append({"path": p, "before": a[k], "after": None})
                else:
                    walk(a[k], b[k], p)
        elif isinstance(a, list):
            if a == b:
                return
            if len(a) == len(b) and all(isinstance(x, dict) for x in a + b):
                for i, (x, y) in enumerate(zip(a, b)):
                    walk(x, y, "%s[%d]" % (path, i))
            else:
                changes.append({"path": path, "before": a, "after": b})
        elif a != b:
            changes.append({"path": path, "before": a, "after": b})

    walk(base, new, "")
    out = []
    for c in changes:
        p = c["path"]
        if p in ("source_prompt", "activity_id") or p.startswith("ai."):
            continue
        if p.endswith(".source_prompt"):
            continue
        out.append(c)
    return out


COUNT_UNIT_RE = re.compile(r"(?<![\d.])(\d+)(?=\s*(?:chances?|wishes?|times|次|回|محاولات|oportunidades))")


_SINGULAR_UNITS = {"chances": "chance", "wishes": "wish", "times": "time"}


def _fix_plurality(text, count):
    if count == 1:
        return re.sub(r"\b1 (chances|wishes|times)\b", lambda m: "1 " + _SINGULAR_UNITS[m.group(1)], text)
    return re.sub(r"\b%d (chance|wish|time)\b" % count, lambda m: "%d %ss" % (count, m.group(1)), text)


def patch_copy_counts(base_copy, old_draws, new_draws, cfg, node, site, gameplay):
    """Keep the operator's own copy when only the number of chances changes.

    Regenerating the whole copy used to replace a custom title/CTA and to write
    English text into non-English locales; this only rewrites the chance count
    inside the existing subtitle/rules, and generates copy only for locales the
    base activity did not have.
    """
    out = {}
    fresh = None
    for locale in cfg["locales"]:
        base = copy.deepcopy((base_copy or {}).get(locale) or {})
        if not base:
            fresh = fresh or build_copy(cfg, node, site, gameplay)
            out[locale] = fresh.get(locale, {})
            continue
        for field in ("subtitle", "rules"):
            value = base.get(field)
            if not isinstance(value, str):
                continue
            if old_draws is not None and old_draws != new_draws:
                value = COUNT_UNIT_RE.sub(
                    lambda m: str(new_draws) if m.group(1) == str(old_draws) else m.group(1), value)
            base[field] = _fix_plurality(value, new_draws)
        out[locale] = base
    return out


def modify_config(prompt, base):
    text = norm(prompt)
    cfg = copy.deepcopy(base)
    changed = False
    draws_changed = False
    m = re.search(r"从\s*(\d+)\s*次(?:改为|改成|变为)\s*(\d+)\s*次", text)
    if not m:
        m = re.search(r"每人(?:基础)?(?:参与)?(?:机会|次数)?\s*(?:从)?\s*(\d+)\s*次(?:改为|改成)\s*(\d+)\s*次", text)
    if m and has(text, "机会", "次数", "参与"):
        new = int(m.group(2))
        if new >= 1:
            cfg["limits"]["per_user_draws"] = new
            if cfg["limits"].get("per_user_wins") is not None and cfg["limits"]["per_user_wins"] > new:
                cfg["limits"]["per_user_wins"] = new
            changed = True
            draws_changed = True
    m = re.search(r"(?:再)?追加\s*(\d+)\s*(?:份|张|个)", text)
    if m and ("库存" in text or "头奖" in text or "奖品" in text):
        inc = int(m.group(1))
        idx = 0
        m2 = re.search(r"tiers?\[(\d+)\]", text)
        if m2:
            idx = int(m2.group(1))
        elif has(text, "二等奖", "第二档"):
            idx = 1
        elif has(text, "三等奖", "第三档"):
            idx = 2
        if idx < len(cfg["tiers"]):
            cfg["tiers"][idx]["stock_total"] = int(cfg["tiers"][idx]["stock_total"]) + inc
            changed = True
    if has(text, "头奖") and has(text, "库存") and "追加" not in text and "改为" in text:
        m = re.search(r"改为\s*(\d+)\s*(?:份|张)", text)
        if m:
            cfg["tiers"][0]["stock_total"] = int(m.group(1))
            changed = True
    if not changed:
        return {"status": "clarification_required", "config": None,
                "issues": [{"path": "limits.per_user_draws", "type": "ambiguous",
                            "message": "没有识别出要修改的字段和值"}],
                "questions": ["请说明要修改的字段（库存、次数、时间等）和目标值。"], "meta": {}}
    cfg["source_prompt"] = prompt
    cfg["assumptions"] = refresh_assumption_values(base.get("assumptions", []), cfg)
    if draws_changed:
        old_draws = (base.get("limits") or {}).get("per_user_draws")
        cfg["copy"] = patch_copy_counts(base.get("copy") or {}, old_draws,
                                        cfg["limits"]["per_user_draws"], cfg, detect_node(text),
                                        SITES.get(cfg["region"], SITES["US"]), cfg["gameplay"])
    errors = validate_config(cfg)
    return {"status": "modified", "config": cfg, "issues": [], "questions": [],
            "changes": diff_configs(base, cfg), "errors": errors, "meta": {}}


def reuse_config(prompt, base):
    text = norm(prompt)
    sites = detect_sites(text)
    target = re.search(r"(?:复制(?:一份)?|复用|拷贝)(?:到|给)\s*(.+)$", text)
    if not target:
        target = re.search(r"(?:给|到)\s*(.+)$", text)
    if target:
        target_sites = detect_sites(target.group(1))
        if len(target_sites) == 1:
            sites = target_sites
    if len(sites) != 1:
        return {"status": "clarification_required", "config": None,
                "issues": [{"path": "region", "type": "ambiguous", "message": "复用目标站点不明确"}],
                "questions": ["请指定要复制到的目标站点。"], "meta": {}}
    cfg = copy.deepcopy(base)
    site = SITES[sites[0]]
    cfg["region"] = sites[0]
    cfg["source_prompt"] = prompt
    new_currency = detect_currency(text) or site["currency"]
    for t in cfg["tiers"]:
        if t["reward"]["type"] in ("coupon", "product"):
            t["reward"]["currency"] = new_currency
    languages = detect_languages(text)
    if languages:
        cfg["locales"] = languages
        cfg["default_locale"] = site["main"] if site["main"] in languages else languages[0]
    else:
        cfg["default_locale"] = cfg["locales"][0] if cfg["locales"] else site["main"]
    dates = parse_date_range(text)
    tz_name, tz_explicit = detect_timezone(text)
    if dates:
        if not tz_name:
            tz_name = site["tz"]
        y1, m1, d1, y2, m2, d2 = dates
        cfg["time_window"] = {"start": iso_local(y1, m1, d1, 0, 0, 0, tz_name),
                              "end": iso_local(y2, m2, d2, 23, 59, 59, tz_name), "timezone": tz_name}
    elif tz_name:
        cfg["time_window"]["timezone"] = tz_name
    cfg["activity_id"] = "%s_%s_%s_%d" % (site["name"].replace("站", ""), cfg["gameplay"],
                                           detect_node(text) or "reuse", YEAR)
    cfg["assumptions"] = refresh_assumption_values(base.get("assumptions", []), cfg)
    cfg["copy"] = base.get("copy", {})
    cfg["theme"] = base.get("theme", {})
    errors = validate_config(cfg)
    return {"status": "reused", "config": cfg, "issues": [], "questions": [],
            "changes": diff_configs(base, cfg), "errors": errors, "meta": {}}


def generate(prompt, base=None, base_task=None):
    text = norm(prompt)
    if base is not None:
        if has(text, "复制", "复用", "复制一份", "拷贝"):
            return reuse_config(prompt, base)
        return modify_config(prompt, base)
    return generate_from_prompt(prompt)


# --------------------------------------------------------------------------- validation / export
def validate_config(cfg):
    errors = []
    if not isinstance(cfg, dict):
        return ["config 必须是对象"]
    for key in ("activity_id", "gameplay", "region", "default_locale"):
        if not isinstance(cfg.get(key), str) or not cfg[key].strip():
            errors.append("%s 必须是非空字符串" % key)
    locales = cfg.get("locales")
    if not isinstance(locales, list) or not locales:
        errors.append("locales 必须是非空数组")
        locales = []
    if cfg.get("default_locale") not in locales:
        errors.append("default_locale 必须在 locales 中")
    lim = cfg.get("limits")
    if not isinstance(lim, dict):
        errors.append("缺少 limits")
        lim = {}
    draws = lim.get("per_user_draws")
    wins = lim.get("per_user_wins")
    if not isinstance(draws, int) or isinstance(draws, bool) or draws < 1:
        errors.append("limits.per_user_draws 必须是 >=1 的整数")
    if wins is not None and (not isinstance(wins, int) or isinstance(wins, bool) or wins < 0):
        errors.append("limits.per_user_wins 必须是 >=0 的整数或 null")
    if isinstance(draws, int) and isinstance(wins, int) and wins > draws:
        errors.append("limits.per_user_wins 不能大于 per_user_draws")
    if lim.get("reset_period") not in ("none", "daily"):
        errors.append("limits.reset_period 只能是 none 或 daily")
    tw = cfg.get("time_window")
    if not isinstance(tw, dict):
        errors.append("缺少 time_window")
    else:
        try:
            start = datetime.fromisoformat(tw["start"])
            end = datetime.fromisoformat(tw["end"])
            if start.tzinfo is None or end.tzinfo is None or start >= end:
                errors.append("time_window.start 必须早于 end 且带时区")
        except Exception:
            errors.append("time_window 必须是带时区偏移的 ISO 8601 时间")
        if not isinstance(tw.get("timezone"), str):
            errors.append("time_window.timezone 必须是 IANA 时区名")
    tiers = cfg.get("tiers")
    if not isinstance(tiers, list) or not tiers:
        errors.append("tiers 必须是非空数组")
        tiers = []
    ids = []
    total = 0.0
    for i, t in enumerate(tiers):
        if not isinstance(t, dict):
            errors.append("tiers[%d] 必须是对象" % i)
            continue
        if not isinstance(t.get("prize_id"), str) or not t["prize_id"]:
            errors.append("tiers[%d].prize_id 必须是非空字符串" % i)
        else:
            ids.append(t["prize_id"])
        p = t.get("probability")
        if not isinstance(p, (int, float)) or isinstance(p, bool) or not (0 <= p <= 1):
            errors.append("tiers[%d].probability 必须在 0 到 1 之间" % i)
        else:
            total += p
        if not isinstance(t.get("stock_total"), int) or isinstance(t.get("stock_total"), bool) or t["stock_total"] < 0:
            errors.append("tiers[%d].stock_total 必须是 >=0 的整数" % i)
        rw = t.get("reward")
        if not isinstance(rw, dict) or rw.get("type") not in ("coupon", "free_shipping", "points", "gift", "product"):
            errors.append("tiers[%d].reward 类型不合法" % i)
        elif rw["type"] in ("coupon", "product") and not re.match(r"^[A-Z]{3}$", str(rw.get("currency", ""))):
            errors.append("tiers[%d].reward.currency 必须是 3 位大写币种" % i)
    if len(set(ids)) != len(ids):
        errors.append("tiers[].prize_id 必须唯一")
    if total > 1.0000001:
        errors.append("各档 probability 之和 %.4f 不能超过 1" % total)
    for e in cfg.get("assumptions", []) if isinstance(cfg.get("assumptions"), list) else []:
        if not all(isinstance(e.get(k), str) and e[k] for k in ("path", "value", "reason")):
            errors.append("assumptions 每项都需要 path、value、reason")
            break
    return errors


def min_config(cfg):
    lim = cfg.get("limits", {})
    return {"activity_id": cfg.get("activity_id", "unnamed"),
            "per_user_draws": lim.get("per_user_draws"),
            "per_user_wins": lim.get("per_user_wins"),
            "time_window": {"start": cfg.get("time_window", {}).get("start"),
                            "end": cfg.get("time_window", {}).get("end")},
            "tiers": [{"prize_id": t["prize_id"], "probability": t["probability"], "stock_total": t["stock_total"]}
                      for t in cfg.get("tiers", [])]}


def summary(cfg):
    if not isinstance(cfg, dict):
        return ""
    site = SITES.get(cfg.get("region"), {"name": cfg.get("region", "站点")})
    lim = cfg.get("limits", {})
    tiers = cfg.get("tiers", [])
    win_total = sum(t.get("probability", 0) for t in tiers)
    parts = []
    for t in tiers:
        rw = t.get("reward", {})
        kind = rw.get("type")
        if kind == "coupon":
            label = "%s %s 券" % (rw.get("value"), rw.get("currency", ""))
        elif kind == "product":
            label = "%s %s 指定商品" % (rw.get("value"), rw.get("currency", ""))
        elif kind == "points":
            label = "%s 积分" % rw.get("value")
        elif kind == "free_shipping":
            label = "免邮"
        else:
            label = "小礼品"
        parts.append("%s（概率 %.1f%%，库存 %s）" % (label, t.get("probability", 0) * 100, t.get("stock_total")))
    reset = "每天重置" if lim.get("reset_period") == "daily" else "整场累计"
    wins = "不限" if lim.get("per_user_wins") is None else lim.get("per_user_wins")
    text = "%s · %s；活动 %s 至 %s；每人 %s 次基础机会（%s），最多中奖 %s 次；共 %d 档：%s；未中奖概率 %.1f%%。" % (
        site.get("name", cfg.get("region")), GAMEPLAY_NAMES.get(cfg.get("gameplay"), cfg.get("gameplay")),
        cfg.get("time_window", {}).get("start", "")[:10], cfg.get("time_window", {}).get("end", "")[:10],
        lim.get("per_user_draws"), reset, wins, len(tiers), "、".join(parts), max(0, 1 - win_total) * 100)
    rules = cfg.get("gameplay_rules", {})
    if rules:
        extra = []
        if "group_size" in rules:
            extra.append("%d 人成团" % rules["group_size"])
        if "leader_bonus_draws" in rules:
            extra.append("团长额外 %d 次" % rules["leader_bonus_draws"])
        if "share_bonus_draws" in rules:
            extra.append("分享额外 %d 次" % rules["share_bonus_draws"])
        if "checkin_days_required" in rules:
            extra.append("连续签到 %d 天" % rules["checkin_days_required"])
        if "invite_required" in rules:
            extra.append("邀请 %d 位好友" % rules["invite_required"])
        if extra:
            text += " 玩法规则：" + "、".join(extra) + "。"
    return text
