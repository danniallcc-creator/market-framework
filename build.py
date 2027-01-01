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
