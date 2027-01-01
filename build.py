# -*- coding: utf-8 -*-
"""主构建：抓数 → 打分 → 写 data/*.json → 渲染 index.html"""
import datetime as dt
from zoneinfo import ZoneInfo
import json
import os
import sys

import pandas as pd

import datafeed as DF
import engine as E
import markets as M
import narrative as N
import sources as S

BASE = os.path.dirname(os.path.abspath(__file__))


def _last(df, col="value"):
    return float(df[col].iloc[-1]) if df is not None and len(df) else None


def _chg(df, n=20, col="value"):
    if df is None or len(df) <= n:
        return None
    return float(df[col].iloc[-1] - df[col].iloc[-1 - n])


def _ma(df, n, col="value"):
    if df is None or len(df) < n:
        return None
    return float(df[col].iloc[-n:].mean())


def build_shared():
    dgs10, dgs2 = DF.fred("DGS10"), DF.fred("DGS2")
    t10y2y, t10y3m = DF.fred("T10Y2Y"), DF.fred("T10Y3M")
    real10 = DF.fred("DFII10")
    hy = DF.fred("BAMLH0A0HYM2")
    nfci = DF.fred("NFCI")
    dxy = DF.fred("DTWEXBGS")
    vix, vix3m = DF.cboe("VIX"), DF.cboe("VIX3M")
    cny_hist = DF.fred("DEXCHUS", cosd="2024-01-01")
    icsa = DF.fred("ICSA", cosd="2023-01-01")
    unrate = DF.fred("UNRATE", cosd="2022-01-01")
    indpro = DF.fred("INDPRO", cosd="2022-01-01")
    tp = DF.fred("THREEFYTP10")
    usdhkd_df = DF.usdhkd()

    pmi = DF.cn_pmi()
    pmi_nbs = DF.cn_pmi_nbs()
    money = DF.cn_money()
    fx = DF.usdcny() or {}

    indpro_yoy = None
    if indpro is not None and len(indpro) > 13:
        indpro_yoy = (indpro["value"].iloc[-1] / indpro["value"].iloc[-13] - 1) * 100

    return {
        "us10": _last(dgs10), "us2": _last(dgs2),
        "us10_2": _last(t10y2y), "us10_3m": _last(t10y3m),
        "real10": _last(real10), "real10_chg": _chg(real10, 20), "real10_ma60": _ma(real10, 60),
        "hy": _last(hy), "hy_chg": _chg(hy, 20), "hy_ma60": _ma(hy, 60),
        "nfci": _last(nfci), "netliq": M.net_liquidity(),
        "vix": _last(vix, "close"), "vix3m": _last(vix3m, "close"), "vix_chg": _chg(vix, 5, "close"),
        "dxy": _last(dxy), "dxy_chg": (dxy["value"].iloc[-1] / dxy["value"].iloc[-21] - 1) * 100 if dxy is not None else None,
        "cny": fx.get("mid"), "cny_chg": (cny_hist["value"].iloc[-1] / cny_hist["value"].iloc[-21] - 1) * 100 if cny_hist is not None else None,
        "pmi_now": float(pmi["value"].iloc[-1]), "pmi_prev": float(pmi["value"].iloc[-2]),
        "pmi_nbs_now": float(pmi_nbs["value"].iloc[-1]) if pmi_nbs is not None and len(pmi_nbs) >= 2 else None,
        "pmi_nbs_prev": float(pmi_nbs["value"].iloc[-2]) if pmi_nbs is not None and len(pmi_nbs) >= 2 else None,
        "pmi_nbs_nmake": float(pmi_nbs["nmake"].iloc[-1]) if pmi_nbs is not None and "nmake" in pmi_nbs and pd.notna(pmi_nbs["nmake"].iloc[-1]) else None,
        "m1": float(money["m1"].iloc[-1]), "m1_prev": float(money["m1"].iloc[-2]),
        "icsa4": float(icsa["value"].iloc[-4:].mean()), "icsa4_prev": float(icsa["value"].iloc[-8:-4].mean()),
        "unrate": float(unrate["value"].iloc[-1]), "unrate_prev": float(unrate["value"].iloc[-2]),
        "indpro_yoy": indpro_yoy, "term_prem": _last(tp),
        "usdhkd": _last(usdhkd_df),
    }


def triggers(m):
    b = m["bench"]; pn = b["piv_next"]; p = b["piv"]
    if m["code"] == "CN":
        return [
            {"type": "加仓", "cond": f'上证收盘站上 {pn["h3"]:.0f}（次日H3）且两市成交额 ≥ 1.65万亿', "then": "总分上修至 55 以上再执行，单笔不超过计划仓位 1/3"},
            {"type": "减仓", "cond": f'上证收盘跌破 {pn["l3"]:.0f}（次日L3）或 {b["ma20"]:.0f}（20日线）', "then": "降至观察仓；融资余额20日转负时优先减双创"},
            {"type": "止损", "cond": f'跌破 {pn["l4"]:.0f}（次日L4）', "then": "趋势判断失效，回到空仓/底仓等待新的底部钝化"},
        ]
    if m["code"] == "HK":
        return [
            {"type": "加仓", "cond": f'恒指收盘站上 {pn["h3"]:.0f} 且南向5日净流入为正', "then": "可先加恒生科技/消费，防守仓用高股息"},
            {"type": "减仓", "cond": f'恒指跌破 {pn["l3"]:.0f} 或 USDHKD 上破 7.84', "then": "港元流动性收紧先减仓，等金管局干预后回补"},
            {"type": "止损", "cond": f'跌破 {pn["l4"]:.0f}', "then": "趋势失效，等南向重新净流入再评估"},
        ]
    ix = next((a for a in m.get("alt", []) if "纳指综合" in a.get("name", "")), None)
    ix_add = f'、纳指综合站上 {ix["piv_next"]["h3"]:.0f}' if ix else ""
    ix_cut = f'（或纳指综合跌破 {ix["piv_next"]["l3"]:.0f}）' if ix else ""
    return [
        {"type": "加仓", "cond": f'标普500收盘站上 {pn["h3"]:.0f}{ix_add} 且 VIX 回落至 20 下方', "then": "先加宽度改善的等权/小盘，站稳200日线再加纳指综合"},
        {"type": "减仓", "cond": f'标普500跌破 {pn["l3"]:.0f}{ix_cut} 或 VIX/VIX3M 上破 1.0', "then": "降仓；实际利率上行时优先减纳指与长久期成长"},
        {"type": "止损", "cond": f'跌破 {pn["l4"]:.0f} 或 HY OAS 20日走阔 >0.3pp', "then": "信用与价格同时转弱，回避至利差回稳"},
    ]


def build_console(sh, markets):
    """把实时宏观与盘面读数翻译成『信号 → 状态 → 操盘动作』操作台。"""
    by_code = {m["code"]: m for m in markets}
    cn, hk, us = by_code["CN"], by_code["HK"], by_code["US"]

    def find_item(m, kw):
        for l in m["layers"]:
            for it in l["items"]:
                if kw in it["name"]:
                    return it
        return {}

    it_cn10 = find_item(cn, "十年期国债收益率")
    it_turn = find_item(cn, "两市成交额")
    it_marg = find_item(cn, "融资余额")
    it_spx200 = find_item(us, "标普500 vs 200日线")
    it_ixic200 = find_item(us, "纳指综合指数 vs 200日线")

    dxy = sh.get("dxy") or 0
    dxy_chg = sh.get("dxy_chg") or 0
    cny = sh.get("cny") or 0
    cny_chg = sh.get("cny_chg") or 0
    us10 = sh.get("us10") or 0
    cn10_val = float(str(it_cn10.get("value", "0")).replace("%", "") or 0)
    turn_val = float(str(it_turn.get("value", "0")).replace("万亿", "") or 0)
    sh_close = cn["bench"]["close"]
    kc = next((a for a in cn.get("alt", []) if "科创50" in a.get("name", "")), None)
    ixic = next((a for a in us.get("alt", []) if "纳指综合" in a.get("name", "")), None)

    spx_above200 = it_spx200.get("score", 0) > 0
    ixic_above200 = it_ixic200.get("score", 0) > 0

    return {
        "cny_spot": round(cny, 4) if cny else None,
        "rows": [
            {
                "signal": "美元广义指数（FRED）",
                "reading": f"{dxy:.1f}（20日 {dxy_chg:+.2f}%）",
                "anchor": "20日涨幅 > +0.5% 视为美元冲高段",
                "status": "冲高压制" if dxy_chg > 0.5 else ("回落缓和" if dxy_chg < -0.5 else "高位盘整"),
                "tone": "down" if dxy_chg > 0.5 else ("up" if dxy_chg < -0.5 else "amber"),
                "action": "美元冲高阶段不加成长，只守红利与机动现金；待20日转负后再考虑给成长加一份。",
            },
            {
                "signal": "人民币汇率（在岸即期）",
                "reading": f"{cny:.4f}（20日 {cny_chg:+.2f}%）",
                "anchor": "6.69–6.73 观察带 ｜ 2027年末基准锚 6.48",
                "status": "强于观察带下沿" if cny and cny < 6.69 else ("观察带内" if cny <= 6.73 else "走贬压力"),
                "tone": "up" if cny and cny < 6.69 else ("amber" if cny <= 6.73 else "down"),
                "action": "汇率偏强说明外资流出压力不大、外部约束主要在利差；未重回走贬前中资红利与内需底仓拿住，科技仍按区间做。",
            },
            {
                "signal": "10年期美债收益率",
                "reading": f"{us10:.2f}%",
                "anchor": "5.00% 多空分界 ｜ 4.80% 估值修复锚",
                "status": "已上破 5.0%" if us10 >= 5.0 else ("回落修复区" if us10 < 4.8 else "临界高位"),
                "tone": "down" if us10 >= 5.0 else ("up" if us10 < 4.8 else "amber"),
                "action": "美债站在 5% 上方全球贴现率承压，减/控美股纳指与港股科技长久期仓位；回落 4.8% 以下再谈估值修复。",
            },
            {
                "signal": "10年期中国国债收益率",
                "reading": f"{cn10_val:.2f}%（{it_cn10.get('delta', '')}）",
                "anchor": "合理区间 1.45%–1.50% ｜ 1.55% 分批配置锚",
                "status": "已触及 1.55% 配置锚" if cn10_val >= 1.55 else ("超涨勿追" if cn10_val < 1.45 else "合理区间内"),
                "tone": "up" if cn10_val >= 1.55 else ("amber" if cn10_val < 1.45 else "neutral"),
                "action": "债牛不追高，回到 1.55% 附近可分批建第一笔利率债/高股息防守仓；降息或政策利率换锚落地兑现一份。",
            },
            {
                "signal": "A股成交额 & 沪市融资余额",
                "reading": f"成交 {it_turn.get('value', '—')} · 融资 {it_marg.get('value', '—')}（{it_marg.get('delta', '')}）",
                "anchor": "反转门槛 1.65万亿 ｜ 观察两融去化是否到位",
                "status": "放量达标" if turn_val >= 1.65 else "缩量存量博弈",
                "tone": "up" if turn_val >= 1.65 else "amber",
                "action": "成交未站上 1.65 万亿前，任何成长股反弹均按存量轮动处理（高抛低吸不恋战）；等两融充分去化再做左侧重仓。",
            },
            {
                "signal": "上证 3,550 & 科创50 20日线",
                "reading": f"上证 {sh_close:.0f}（距3550 {sh_close - 3550:+.0f}点）" + (f" · 科创50 {kc['close']:.0f}/MA20 {kc['ma20']:.0f}" if kc else ""),
                "anchor": "上证 3,550 防守位 ｜ 科创50 20日解套线",
                "status": "跌破 3,550" if sh_close < 3550 else ("距支撑较近" if sh_close < 3630 else "支撑上方"),
                "tone": "down" if sh_close < 3550 else ("amber" if sh_close < 3630 else "up"),
                "action": "守住 3,550 保留红利底仓；跌破 3,550 且融资继续回落则先减不加；科创50 收复 20 日线前半导体只回收现金不追涨。",
            },
            {
                "signal": "标普500 & 纳指综合 200日线",
                "reading": f"标普 {us['bench']['close']:.0f}/{it_spx200.get('delta', '').replace('200日线 ', 'MA200 ')}" + (f" · 纳指综合 {ixic['close']:.0f}/{it_ixic200.get('delta', '').replace('200日线 ', 'MA200 ')}" if ixic else ""),
                "anchor": "200日牛熊分界线 + 观察池宽度",
                "status": "双双站上 200日线" if (spx_above200 and ixic_above200) else ("双双跌破 200日线" if (not spx_above200 and not ixic_above200) else "指数分化"),
                "tone": "up" if (spx_above200 and ixic_above200) else ("down" if (not spx_above200 and not ixic_above200) else "amber"),
                "action": "跌破 200 日线且宽度偏弱时反弹先当反抽，严守仓位上限；待标普与纳指综合重新站稳 200 日线后再打第二笔。",
            },
        ],
    }


def main():
    sh = build_shared()
    shared_stale = sorted(k for k, v in DF._status.items() if v.get("stale"))
    out = {"generated_at": dt.datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M") + " 北京时间", "markets": []}
    prev_path = os.path.join(BASE, "data", "snapshot.json")
    prev = {}
    if os.path.exists(prev_path):
        try:
            prev = {x["code"]: x for x in json.load(open(prev_path, encoding="utf-8")).get("markets", [])}
        except Exception:
            prev = {}
    for fn in (M.build_cn, M.build_hk, M.build_us):
        code = {"build_cn": "CN", "build_hk": "HK", "build_us": "US"}[fn.__name__]
        before = set(DF._status)
        try:
            m = fn(sh)
            m["stale"] = False
            touched = set(DF._status) - before
            m["stale_keys"] = sorted(set(shared_stale) | {k for k in touched if DF._status[k].get("stale")})
        except Exception as e:
            print("!! market failed:", code, repr(e)[:200])
            if code in prev:
                m = dict(prev[code]); m["stale"] = True
                m["stale_keys"] = sorted(set(m.get("stale_keys", [])) | set(shared_stale))
                m["notes"] = list(m.get("notes", [])) + [f"本次抓取失败（{type(e).__name__}），沿用上一版快照。"]
            else:
                raise
        m["partial"] = bool(m.get("stale") or m.get("stale_keys"))
        if "triggers" not in m:
            m["triggers"] = triggers(m)
        out["markets"].append(m)

    os.makedirs(os.path.join(BASE, "data"), exist_ok=True)
    hp = os.path.join(BASE, "data", "history.json")
    hist = json.load(open(hp, encoding="utf-8")) if os.path.exists(hp) else {}
    for m in out["markets"]:
        hist.setdefault(m["code"], {})[m["bench"]["date"]] = m["score"]
    json.dump(hist, open(hp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    out["history"] = hist

    stale = {k: v for k, v in DF._status.items() if v.get("stale")}
    out["data_health"] = {"stale_keys": list(stale.keys()), "n_sources": len(DF._status)}
    out["narrative"] = N.build(out["markets"])
    out["console"] = build_console(sh, out["markets"])
    out["sources"] = S.status(DF._status)
    out["not_connected"] = S.NOT_CONNECTED
    DF.save_seed(["cn_pmi_nbs", "val_HKHSI", "val_SP500", "hk_short", "cboe_pc", "cftc_sp500", "cn_breadth", "cn_pe", "cn_div", "hk_south", "cn_pmi", "cn_money", "cn_bond", "cn_margin", "cn_turnover", "usdcny", "hkma"])
    with open(os.path.join(BASE, "data", "snapshot.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    tpl = open(os.path.join(BASE, "template.html"), encoding="utf-8").read()
    html = tpl.replace("/*__DATA__*/null", json.dumps(out, ensure_ascii=False))
    with open(os.path.join(BASE, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)
    print("built", out["generated_at"], [(m["code"], m["score"], m["verdict"]["label"]) for m in out["markets"]])
    if stale:
        print("stale:", list(stale.keys()))


if __name__ == "__main__":
    import traceback
    try:
        main()
    except Exception:
        # 整体失败时不写文件，保留上一版可用页面，并让 Actions 显示失败
        traceback.print_exc()
        print("BUILD FAILED: 保留上一版 index.html / snapshot.json")
        sys.exit(1)
