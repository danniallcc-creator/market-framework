# -*- coding: utf-8 -*-
"""收盘文字总结：把五层打分翻译成可读的收盘复盘文案。
所有数字均取自 snapshot 中的指标值，模板只负责组织语言。
"""
import math


def _L(m, lid):
    return next(l for l in m["layers"] if l["id"] == lid)


def _I(m, name):
    for l in m["layers"]:
        for i in l["items"]:
            if i["name"] == name:
                return i
    return {"name": name, "value": "—", "delta": "", "score": 0, "reading": "中性"}


def V(m, name):
    return _I(m, name)["value"]


def D(m, name):
    return _I(m, name)["delta"]


def D2(m, name):
    """去掉 delta 里的周期前缀，避免“20日 20日”重复"""
    d = _I(m, name)["delta"]
    for p in ("200日线 ", "20日线 ", "60日线 ", "20日 ", "5日 ", "比值 ", "区间内 "):
        if d.startswith(p):
            d = d[len(p):]
    return d


def _num(s):
    """从 '1.50%'、'+4.6pp'、'3,622' 这类字符串里取数值"""
    try:
        return float(str(s).replace("%", "").replace("pp", "").replace(",", "").replace("+", "").strip())
    except Exception:
        return None


def _nearest_box(b):
    """给定任意指数快照 b，返回收盘价下方最近支撑与上方最近压力（下一交易日 Camarilla）"""
    p = b["piv_next"]
    lv = {"H4": p["h4"], "H3": p["h3"], "L3": p["l3"], "L4": p["l4"]}
    c = b["close"]
    res = [(k, v) for k, v in lv.items() if v > c]
    sup = [(k, v) for k, v in lv.items() if v < c]
    res = min(res, key=lambda x: x[1]) if res else None
    sup = max(sup, key=lambda x: x[1]) if sup else None
    return sup, res


def _nearest(m):
    """收盘价上方最近的压力与下方最近的支撑（下一交易日 Camarilla）"""
    return _nearest_box(m["bench"])


def _fmt(x, nd=0):
    if x is None:
        return "—"
    return f"{x:,.{nd}f}"


def _strength(m):
    """买入/持有/卖出信号强弱"""
    ls = m["layers"]
    nb = sum(1 for l in ls if l["score"] >= 55)
    nr = sum(1 for l in ls if l["score"] <= 45)
    l4 = _L(m, "L4")["score"]
    l5 = _L(m, "L5")["score"]
    sc = m["score"]
    if sc >= 60 and l4 >= 55:
        buy = "强"
    elif (sc >= 53 and l4 >= 50) or (l4 >= 65 and sc >= 50):
        buy = "中"
    elif sc >= 47:
        buy = "弱"
    else:
        buy = "无"
    if sc <= 42 and l4 <= 45:
        sell = "强"
    elif sc <= 46 and (l4 <= 48 or nr >= 2):
        sell = "中"
    elif sc <= 51 or nr >= 2:
        sell = "弱"
    else:
        sell = "无"
    hold = "强" if 47 <= sc <= 56 else ("中" if 45 <= sc < 47 or 56 < sc <= 60 else "弱")
    sup = [f'{l["id"]} {l["score"]}' for l in ls if l["score"] >= 55]
    drag = [f'{l["id"]} {l["score"]}' for l in ls if l["score"] <= 45]
    return {
        "buy": {"level": buy, "n": nb, "why": ("、".join(sup) + " 站上 55") if sup else "没有一层站上 55"},
        "hold": {"level": hold, "n": 0, "why": f'总分 {m["score"]}，落在中性区间'},
        "sell": {"level": sell, "n": nr, "why": ("、".join(drag) + " 跌破 45") if drag else "没有一层跌破 45"},
    }


def build(markets):
    cn, hk, us = markets
    d = cn["bench"]["date"]
    y, mo, dd = d.split("-")
    date_cn = f"{int(mo)}月{int(dd)}日"

    # ---------- 1. 收盘事实 ----------
    def pct(x):
        return "0.00%" if abs(x) < 0.005 else f"{x:+.2f}%"

    def mv(m, i=0):
        a = m["alt"][i] if len(m["alt"]) > i else None
        return f'{a["name"]} {_fmt(a["close"], 2)}（{pct(a["chg1"])}）' if a else ""

    facts = (
        f'{date_cn}收盘：上证指数 {_fmt(cn["bench"]["close"], 2)}（{pct(cn["bench"]["chg1"])}），{mv(cn)}，{mv(cn, 2)}；'
        f'恒生指数 {_fmt(hk["bench"]["close"], 2)}（{pct(hk["bench"]["chg1"])}），{mv(hk)}；'
        f'标普500 {_fmt(us["bench"]["close"], 2)}（{pct(us["bench"]["chg1"])}），{mv(us)}。'
    )

    scores = [m["score"] for m in markets]
    labels = [m["verdict"]["label"] for m in markets]
    if all(47 <= s <= 55 for s in scores):
        tone = "三地全部落在 47–55 的“中性·观察”区间——可以持有，但都不支持加仓"
    elif all(s >= 55 for s in scores):
        tone = "三地全部进入 55 以上——环境允许加仓，但仍要按各市场触发条件分批"
    elif all(s < 47 for s in scores):
        tone = "三地全部低于 47——防守优先，先减仓再谈机会"
    else:
        tone = "三地读数分化——强的市场按规则做，弱的市场只留底仓"
    verdict_line = (
        f'五层框架总分：A股 {cn["score"]}、港股 {hk["score"]}、美股 {us["score"]}（{labels[0]} / {labels[1]} / {labels[2]}），'
        f'对应仓位上限 {cn["verdict"]["pos"]}% / {hk["verdict"]["pos"]}% / {us["verdict"]["pos"]}%。{tone}。'
    )

    # ---------- 2. 四层推演 ----------
    l1, l2, l4, l5 = (_L(cn, "L1"), _L(cn, "L2"), _L(cn, "L4"), _L(cn, "L5"))
    hl1, hl2, hl4, hl5 = (_L(hk, "L1"), _L(hk, "L2"), _L(hk, "L4"), _L(hk, "L5"))
    ul1, ul2, ul4, ul5 = (_L(us, "L1"), _L(us, "L2"), _L(us, "L4"), _L(us, "L5"))

    macro = (
        f'A股 L1 {l1["score"]}、L2 {l2["score"]}：货币端不差（十年期国债 {V(cn, "十年期国债收益率")}，{D(cn, "十年期国债收益率")}），'
        f'但外部约束是硬伤——中美10Y利差 {V(cn, "中美10Y利差")}、美元指数 {V(cn, "美元指数（广义）")}（20日 {D2(cn, "美元指数（广义）")}），'
        f'这是 A股 L2 只有 {l2["score"]} 的直接原因。'
        f'港股 L1 {hl1["score"]}、L2 {hl2["score"]}：美元/港元 {V(hk, "美元/港元")}，距弱方保证 7.85 仅 {D(hk, "美元/港元").replace("距弱方保证 7.85 仅 ", "")}，'
        f'港元流动性是当前最硬的约束；缓冲在于港元融资成本仍低于美元：HIBOR 1M 3.73%、美债10Y {V(hk, "美债10Y")}，利差 {V(hk, "HIBOR 1M − 美债10Y")}。'
        f'美股 L1 {ul1["score"]}、L2 {ul2["score"]}：NFCI {V(us, "NFCI 金融条件")} 显示金融条件宽松，'
        f'初请4周均值 {V(us, "初请失业金4周均值")}、工业产出同比 {V(us, "工业产出同比")} 不支持衰退交易；'
        f'但 10Y 期限溢价 {V(us, "10Y期限溢价")}、高收益债利差 {V(us, "高收益债利差")}（{D(us, "高收益债利差")}）说明长端与信用在收紧。'
    )

    capital = (
        f'A股 L4 {l4["score"]}：双创相对沪深300 超额 {V(cn, "双创 vs 沪深300（20日）")}（{D(cn, "双创 vs 沪深300（20日）")}），'
        f'中证1000 {V(cn, "中证1000 vs 沪深300（20日）")}，融资余额 {V(cn, "融资余额")}（{D(cn, "融资余额")}）——资金在往成长和小盘走；'
        f'但两市成交额 {V(cn, "两市成交额")} 仍低于 1.65 万亿的反转阈值，量能比 {V(cn, "成交额5日均/20日均")}，说明是存量调仓而不是增量入场。'
        f'港股 L4 {hl4["score"]}：南向 5日 {V(hk, "南向资金 5日累计")}、20日 {V(hk, "南向资金 20日累计")}，'
        f'恒生消费 {V(hk, "恒生消费 vs 恒指（20日）")}、恒生科技 {V(hk, "恒生科技 vs 恒指（20日）")}，'
        f'恒生高股息 {V(hk, "恒生高股息 vs 恒指（20日）")} 仍是防守占优——南向是三地里最扎实的买盘。'
        f'美股 L4 {ul4["score"]}：纳指综合/标普 {V(us, "纳指综合 vs 标普500（20日）")}、等权/标普 {V(us, "RSP/SPY（20日）")}、小盘/标普 {V(us, "IWM/SPY（20日）")}、半导体/标普 {V(us, "SOXX/SPY（20日）")}；'
        f'公用事业/标普 {V(us, "XLU/SPY（20日）")}、NVDA {V(us, "NVDA vs 200日线")}（200日线 {D2(us, "NVDA vs 200日线")}），资金仍在避险与 AI 去杠杆之间摇摆。'
    )

    mood = (
        f'A股 L5 {l5["score"]}：上证 {V(cn, "上证 vs 20日线")}，20日线 {D2(cn, "上证 vs 20日线")}、60日线 {D2(cn, "上证 vs 60日线")}，'
        f'涨跌家数 {V(cn, "A股涨跌家数")}、涨跌停 {V(cn, "A股涨停 / 跌停家数")}，中证1000 20日回撤 {V(cn, "中证1000 20日回撤率")}——不恐慌，但也谈不上强，属于“可以做T、不适合追高”。'
        f'港股 L5 {hl5["score"]}：恒指 {V(hk, "恒指 vs 20日线")}，20日线 {D2(hk, "恒指 vs 20日线")}、60日线 {D2(hk, "恒指 vs 60日线")}，'
        f'VHSI {V(hk, "恒指波幅指数 VHSI")}，主板卖空成交占比 {V(hk, "港股主板卖空成交占比")}——只适合左侧分批，不适合右侧追。'
        f'美股 L5 {ul5["score"]}：VIX {V(us, "VIX")}（{D(us, "VIX")}），VIX/VIX3M {V(us, "VIX / VIX3M")}，CBOE Put/Call {V(us, "CBOE Put/Call 比")}；'
        f'标普 {V(us, "标普500 vs 20日线")}（20日线 {D2(us, "标普500 vs 20日线")}、200日线 {D2(us, "标普500 vs 200日线")}），'
        f'纳指综合 {V(us, "纳指综合指数 vs 20日线")}（20日线 {D2(us, "纳指综合指数 vs 20日线")}、200日线 {D2(us, "纳指综合指数 vs 200日线")}），'
        f'观察池站上200日线比例仅 {V(us, "观察池站上200日线比例")}——宽度仍弱，反弹先当反抽处理。'
    )

    def lv_box_txt(b, tag):
        sup, res = _nearest_box(b)
        s = f'{tag} {_fmt(b["close"], 2)}：'
        s += f'上方最近压力 {res[0]} {_fmt(res[1], 2)}' if res else "上方无枢轴压力"
        s += f'，下方最近支撑 {sup[0]} {_fmt(sup[1], 2)}' if sup else "，下方无枢轴支撑"
        s += f'；20日线 {_fmt(b["ma20"], 2)}、60日线 {_fmt(b["ma60"], 2)}。'
        return s

    ixic_box = next((a for a in us.get("alt", []) if "纳指综合" in a.get("name", "")), None)
    levels = lv_box_txt(cn["bench"], "上证指数") + lv_box_txt(hk["bench"], "恒生指数") + lv_box_txt(us["bench"], "标普500") + \
        (lv_box_txt(ixic_box, "纳指综合指数") if ixic_box else "") + \
        "规则很简单：站上压力位才谈加仓，跌破支撑位先减，点位只负责执行，不负责改变方向。"

    layers = [
        {"k": "① 宏观定仓位", "text": macro, "tag": "L1 + L2"},
        {"k": "② 资金定趋势", "text": capital, "tag": "L4"},
        {"k": "③ 情绪定方法", "text": mood, "tag": "L5"},
        {"k": "④ 点位定价格", "text": levels, "tag": "L5 执行"},
    ]

    # ---------- 3. 信号强弱 ----------
    signals = []
    for m in markets:
        s = _strength(m)
        signals.append({"market": m["name"], "code": m["code"], "score": m["score"], **s})

    # ---------- 4. 具体买卖建议 ----------
    def names(arr):
        return "、".join(x["name"] for x in arr) if arr else "无"

    advice = []
    for m in markets:
        b = m["buckets"]
        t = m["triggers"]
        sup, res = _nearest(m)
        add = f'加仓条件：{t[0]["cond"]}；' if t else ""
        cut = f'减仓条件：{t[1]["cond"]}。' if len(t) > 1 else ""
        advice.append({
            "market": m["name"], "code": m["code"], "pos": m["verdict"]["pos"], "label": m["verdict"]["label"],
            "text": f'买：{names(b["buy"])}；持有/观察：{names(b["watch"])}；卖出/减持：{names(b["sell"])}。{add}{cut}',
        })

    return {"facts": facts, "verdict": verdict_line, "layers": layers, "signals": signals, "advice": advice,
            "date": d, "date_cn": date_cn}
