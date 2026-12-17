# -*- coding: utf-8 -*-
"""五层嵌套看盘引擎：把行情/宏观数据转成可解释的分层打分与买卖结论。
分数口径：单指标 score ∈ [-2,2]；层得分 = 指标加权均值线性映射到 0–100（50=中性）；
市场总分 = 各层得分按权重加权。
"""
import datetime as dt
import math
import pandas as pd

import datafeed as DF

READ = {2: "强多", 1: "偏多", 0: "中性", -1: "偏空", -2: "强空"}


# ---------------- 基础工具 ----------------
def _r(x, n=2):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), n)


def chg(df, n):
    if df is None or len(df) <= n:
        return None
    return (df["close"].iloc[-1] / df["close"].iloc[-1 - n] - 1) * 100


def ma(df, n):
    if df is None or len(df) < n:
        return None
    return float(df["close"].iloc[-n:].mean())


def dd(df, n):
    if df is None or len(df) < n:
        return None
    return (df["close"].iloc[-1] / df["close"].iloc[-n:].max() - 1) * 100


def rvol(df, n=20):
    if df is None or len(df) <= n:
        return None
    r = df["close"].pct_change().dropna().iloc[-n:]
    return float(r.std() * math.sqrt(252) * 100)


def rs(a, b, n=20):
    ca, cb = chg(a, n), chg(b, n)
    if ca is None or cb is None:
        return None
    return ca - cb


def camarilla(h, l, c):
    rng = h - l
    return {
        "h4": c + rng * 1.1 / 2, "h3": c + rng * 1.1 / 4,
        "l3": c - rng * 1.1 / 4, "l4": c - rng * 1.1 / 2,
        "p": (h + l + c) / 3,
        "rng": rng,
    }


def snap(df, name=""):
    if df is None or len(df) < 2:
        return None
    c = float(df["close"].iloc[-1])
    out = {
        "date": str(df["date"].iloc[-1].date()),
        "close": _r(c), "prev": _r(df["close"].iloc[-2]),
        "chg1": _r((c / df["close"].iloc[-2] - 1) * 100),
        "chg5": _r(chg(df, 5)), "chg20": _r(chg(df, 20)), "chg60": _r(chg(df, 60)),
        "ma20": _r(ma(df, 20)), "ma60": _r(ma(df, 60)),
        "dd20": _r(dd(df, 20)), "dd60": _r(dd(df, 60)),
        "vol20": _r(rvol(df, 20)), "vol60": _r(rvol(df, 60)),
        "hi52": _r(float(df["close"].iloc[-252:].max())),
        "lo52": _r(float(df["close"].iloc[-252:].min())),
        "off52": _r((c / float(df["close"].iloc[-252:].max()) - 1) * 100),
    }
    prev = df.iloc[-2]
    out["piv"] = {k: _r(v) for k, v in camarilla(float(prev["high"]), float(prev["low"]), float(prev["close"])).items()}
    last = df.iloc[-1]
    out["piv_next"] = {k: _r(v) for k, v in camarilla(float(last["high"]), float(last["low"]), c).items()}
    out["name"] = name
    return out


def it(name, value, delta, score, rule, src, note=""):
    s = int(max(-2, min(2, round(score))))
    return {"name": name, "value": value, "delta": delta, "score": s, "reading": READ[s], "rule": rule, "src": src, "note": note}


def layer(lid, name, role, weight, items):
    w = [1.0] * len(items)
    avg = sum(i["score"] * wi for i, wi in zip(items, w)) / sum(w)
    return {"id": lid, "name": name, "role": role, "weight": weight, "raw": round(avg, 2),
            "score": round((avg + 2) / 4 * 100, 1), "items": items}


# ---------------- 结论 ----------------
def verdict(score):
    if score >= 62:
        return {"label": "买入", "code": "buy", "pos": min(90, round((score - 35) * 2)), "desc": "五层共振偏多，可按节奏加仓"}
    if score >= 55:
        return {"label": "偏多·观察", "code": "lean_buy", "pos": min(80, round((score - 35) * 2)), "desc": "多数层偏多但未共振，小仓试、等确认"}
    if score >= 47:
        return {"label": "中性·观察", "code": "neutral", "pos": max(10, round((score - 35) * 2)), "desc": "多空抵消，持有为主、不追高"}
    if score >= 40:
        return {"label": "偏空·观察", "code": "lean_sell", "pos": max(0, round((score - 35) * 2)), "desc": "拖累层占优，减仓等信号"}
    return {"label": "卖出", "code": "sell", "pos": 0, "desc": "多层转空，回避或只留底仓"}


def drivers(items, k=2):
    s = sorted(items, key=lambda x: x["score"])
    neg = [f'{i["name"]}（{i["value"]}）' for i in s[:k] if i["score"] < 0]
    pos = [f'{i["name"]}（{i["value"]}）' for i in s[::-1][:k] if i["score"] > 0]
    return neg, pos


def summary_text(layers, score):
    allit = [i for l in layers for i in l["items"]]
    neg, pos = drivers(allit, 3)
    v = verdict(score)
    t = f'总分 {score}，{v["label"]}，建议仓位上限约 {v["pos"]}%。'
    if pos:
        t += "主要支撑：" + "、".join(pos) + "。"
    if neg:
        t += "主要拖累：" + "、".join(neg) + "。"
    if not pos and not neg:
        t += "各层读数接近中性。"
    return t


# ---------------- 板块/风格排序 ----------------
def rank_sleeves(bench, sleeves, market_score):
    rows = []
    for s in sleeves:
        if s["df"] is None or len(s["df"]) < 61:
            continue
        sn = snap(s["df"], s["meta"]["name"])
        r = rs(s["df"], bench, 20)
        r5 = rs(s["df"], bench, 5)
        above20 = 1 if sn["close"] > (sn["ma20"] or 0) else -1
        above60 = 1 if sn["close"] > (sn["ma60"] or 0) else -1
        sc = 0.45 * max(-2, min(2, (r or 0) / 3)) + 0.2 * max(-2, min(2, (r5 or 0) / 1.5)) + 0.2 * above20 + 0.15 * above60
        rows.append({**s["meta"], "close": sn["close"], "chg1": sn["chg1"], "rs20": _r(r), "rs5": _r(r5),
                     "above20": above20 > 0, "above60": above60 > 0, "dd20": sn["dd20"], "score": round(sc, 2)})
    rows.sort(key=lambda x: -x["score"])
    return rows


def buckets(rows, market_score):
    buy, watch, sell = [], [], []
    for r in rows:
        if r["score"] >= 0.55 and market_score >= 47:
            buy.append(r)
        elif r["score"] <= -0.30 and market_score < 62:
            sell.append(r)
        else:
            watch.append(r)
    if market_score < 47:
        for r in buy:
            r["why"] = "自身强但市场总分低于47，暂列观察"
        watch = buy + watch
        buy = []
    return buy, watch, sell


def _why(r, tag):
    if tag == "buy":
        return f'20日相对基准超额 {r["rs20"]:+.1f}pp，' + ("站上20/60日线" if r["above20"] and r["above60"] else "站上20日线" if r["above20"] else "均线未修复")
    if tag == "sell":
        return f'20日相对基准超额 {r["rs20"]:+.1f}pp，' + ("跌破20/60日线" if not r["above20"] and not r["above60"] else "跌破20日线" if not r["above20"] else "均线尚在")
    return f'20日相对基准超额 {r["rs20"]:+.1f}pp，' + ("站上20日线" if r["above20"] else "未站上20日线")


def pack_buckets(rows, market_score):
    b, w, s = buckets(rows, market_score)
    out = {"buy": [], "watch": [], "sell": []}
    for tag, arr in (("buy", b), ("watch", w), ("sell", s)):
        for r in arr:
            out[tag].append({"name": r["name"], "code": r["code"], "close": r["close"], "chg1": r["chg1"],
                             "rs20": r["rs20"], "dd20": r["dd20"], "style": r.get("style", ""), "why": r.get("why") or _why(r, tag)})
    return out
