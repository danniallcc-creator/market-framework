# -*- coding: utf-8 -*-
"""三个市场的数据装配：把原始序列转成五层指标 + 结论 + 观察池排序。"""
import datetime as dt
import pandas as pd

import datafeed as DF
import engine as E


# ---------------- 通用 ----------------
def asof(df, date):
    if df is None or len(df) == 0:
        return None
    d = df[df["date"] <= date]
    if len(d) == 0:
        return None
    return float(d.iloc[-1]["value"])


def vchg(df, n=20):
    """序列 n 个观测前的变化"""
    if df is None or len(df) <= n:
        return None
    return float(df["value"].iloc[-1] - df["value"].iloc[-1 - n])


def ratio_chg(df, n=20):
    if df is None or len(df) <= n:
        return None
    return (df["value"].iloc[-1] / df["value"].iloc[-1 - n] - 1) * 100


def net_liquidity():
    w, t, r = DF.fred("WALCL"), DF.fred("WTREGEN"), DF.fred("RRPONTSYD")
    if w is None or t is None or r is None:
        return None
    last_date = min(w["date"].iloc[-1], t["date"].iloc[-1], r["date"].iloc[-1])
    def nl(d):
        ww, tt, rr = asof(w, d), asof(t, d), asof(r, d)
        if ww is None or tt is None or rr is None:
            return None
        return (ww - tt) / 1e6 - rr / 1e3  # 万亿美元
    now = nl(last_date)
    month_ago = nl(last_date - pd.Timedelta(days=28))
    return {"now": now, "chg4w": None if now is None or month_ago is None else now - month_ago, "date": str(last_date.date())}


def cam_pos(sn):
    """收盘价在上一交易日 Camarilla 区间中的位置"""
    p = sn["piv"]
    c = sn["close"]
    if c >= p["h3"]:
        return 2, f'收于 H3({p["h3"]}) 上方'
    if c >= p["p"]:
        return 1, f'收于枢轴 {p["p"]} 与 H3({p["h3"]}) 之间'
    if c >= p["l3"]:
        return -1, f'收于枢轴 {p["p"]} 与 L3({p["l3"]}) 之间'
    return -2, f'收于 L3({p["l3"]}) 下方'


def breadth200(etfs):
    n = up = 0
    for d in etfs:
        if d is None or len(d) < 201:
            continue
        n += 1
        up += 1 if d["close"].iloc[-1] > d["close"].iloc[-200:].mean() else 0
    return (up / n * 100 if n else None), n


# ---------------- A股 ----------------
CN_IDX = {
    "上证指数": "sh000001", "沪深300": "sh000300", "上证50": "sh000016", "中证500": "sh000905",
    "中证1000": "sh000852", "创业板指": "sz399006", "科创50": "sh000688",
    "上证红利": "sh000015", "中证红利": "sh000922",
}


def build_cn(shared):
    idx = {k: DF.sina_index_cn(v) for k, v in CN_IDX.items()}
    s_sh = E.snap(idx["上证指数"], "上证指数")
    s_hs = E.snap(idx["沪深300"], "沪深300")
    s_cy = E.snap(idx["创业板指"], "创业板指")
    s_kc = E.snap(idx["科创50"], "科创50")
    s_zz = E.snap(idx["中证1000"], "中证1000")

    pmi = DF.cn_pmi()
    money = DF.cn_money()
    bond = DF.cn_bond_yield()
    pe = DF.cn_pe()
    div = DF.cn_dividend()
    margin = DF.cn_margin()
    turn = DF.cn_turnover()
    br_cn = DF.cn_breadth()

    pmi_now, pmi_prev = float(pmi["value"].iloc[-1]), float(pmi["value"].iloc[-2])
    pmi_nbs_now, pmi_nbs_prev = shared.get("pmi_nbs_now"), shared.get("pmi_nbs_prev")
    pmi_nbs_nmake = shared.get("pmi_nbs_nmake")
    m1, m1_prev = float(money["m1"].iloc[-1]), float(money["m1"].iloc[-2])
    m2 = float(money["m2"].iloc[-1])
    cn10 = float(bond["cn10y"].iloc[-1])
    cn10_chg = float(bond["cn10y"].iloc[-1] - bond["cn10y"].iloc[0]) * 100
    cn3 = float(bond["cn3y"].iloc[-1])
    term = cn10 - cn3

    pe_ttm = float(pe["pe_ttm"].iloc[-1]); pe_med = float(pe["pe_median_static"].iloc[-1])
    pe_med_chg = pe_med - float(pe["pe_median_static"].iloc[-21]) if len(pe) > 21 else None
    ey = 100 / pe_ttm
    erp = ey - cn10
    dy = float(div["yield"].iloc[-1]); dy_spread = dy - cn10

    rz = float(margin["rz"].iloc[-1]) / 1e12
    rz_chg = (rz / (float(margin["rz"].iloc[-21]) / 1e12) - 1) * 100 if len(margin) > 21 else None

    amt = float(turn["amount"].iloc[-1]) / 1e4  # 万亿
    amt5 = float(turn["amount"].iloc[-5:].mean()) / 1e4
    amt20 = float(turn["amount"].iloc[-20:].mean()) / 1e4 if len(turn) >= 20 else amt5

    us10 = shared["us10"]; us2 = shared["us2"]; us10_2 = shared["us10_2"]
    spread = cn10 - us10
    dxy_chg = shared["dxy_chg"]
    cny = shared["cny"]; cny_chg = shared["cny_chg"]

    rs_cy = E.rs(idx["创业板指"], idx["沪深300"], 20)
    rs_kc = E.rs(idx["科创50"], idx["沪深300"], 20)
    rs_cykc = (rs_cy + rs_kc) / 2
    rs_hl = E.rs(idx["上证红利"], idx["沪深300"], 20)
    rs_zz = E.rs(idx["中证1000"], idx["沪深300"], 20)
    rs_cy_sh = E.rs(idx["创业板指"], idx["上证指数"], 20)

    def sc_rs(x, a=3):
        return 2 if x > a else 1 if x > 0 else -1 if x > -a else -2

    L1 = E.layer("L1", "金融周期·货币环境", "定大环境", 15, [
        E.it("M1同比", f"{m1:.1f}%", f"前值 {m1_prev:.1f}%，{'回落' if m1 < m1_prev else '回升'} {abs(m1 - m1_prev):.1f}pp",
             (1 if m1 >= 6 else 0 if m1 >= 4 else -1) + (-1 if m1 < m1_prev else 1 if m1 > m1_prev else 0),
             "M1同比≥6%=+1，4–6%=0，<4%=-1；较前值回落再-1", "央行/新浪财经"),
        E.it("M1−M2剪刀差", f"{m1 - m2:.1f}pp", f"M2 {m2:.1f}%", 1 if m1 - m2 >= -1 else 0 if m1 - m2 >= -3 else -1,
             "≥-1pp=+1（资金活化），-3~-1pp=0，<-3pp=-1", "央行/新浪财经"),
        E.it("十年期国债收益率", f"{cn10:.2f}%", f"近20日 {cn10_chg:+.0f}bp", 1 if cn10_chg < 0 else -1,
             "国债收益率下行=货币宽松、分母改善→+1；上行→-1", "中债估值中心"),
        E.it("国债10Y−3Y期限利差", f"{term:.2f}pp", f"10Y {cn10:.2f} / 3Y {cn3:.2f}", 1 if term >= 0.3 else 0 if term >= 0 else -1,
             "≥0.3pp 陡峭（宽松预期）=+1；0–0.3pp=0；倒挂=-1", "中债估值中心"),
    ])

    l2_items = []
    if pmi_nbs_now is not None and pmi_nbs_prev is not None:
        nmake_txt = f"；非制造 {pmi_nbs_nmake:.1f}" if pmi_nbs_nmake is not None else ""
        l2_items.append(E.it(
            "制造业PMI（国家统计局）", f"{pmi_nbs_now:.1f}", f"前值 {pmi_nbs_prev:.1f}（{pmi_nbs_now - pmi_nbs_prev:+.1f}{nmake_txt}）",
            (1 if pmi_nbs_now >= 51 else 0 if pmi_nbs_now >= 50 else -1) + (-1 if pmi_nbs_now - pmi_nbs_prev <= -0.3 else 0),
            "≥51=+1，50–51=0，<50=-1；单月回落≥0.3 再-1（官方大中型与内需样本）", "国家统计局/东财数据中心"
        ))
    l2_items += [
        E.it("制造业PMI（标普中国）", f"{pmi_now:.1f}", f"前值 {pmi_prev:.1f}（{pmi_now - pmi_prev:+.1f}）",
             (1 if pmi_now >= 51 else 0 if pmi_now >= 50 else -1) + (-1 if pmi_now - pmi_prev <= -0.3 else 0),
             "≥51=+1，50–51=0，<50=-1；单月回落≥0.3 再-1（中小与出口样本）", "标普全球/财新 PMI（ccxe）"),
        E.it("中美10Y利差", f"{spread:.2f}pp", f"中 {cn10:.2f}% / 美 {us10:.2f}%", -2 if spread < -2 else 0 if spread < -1 else 1,
             "≥-1pp=+1；-2~-1pp=0；<-2pp=-2（外部约束强）", "中债/FRED"),
        E.it("美元指数（广义）", f"{shared['dxy']:.1f}", f"20日 {dxy_chg:+.2f}%", -1 if dxy_chg > 0.5 else 0 if dxy_chg > -0.5 else 1,
             "20日走强>0.5%=-1（压制风险资产），走弱<-0.5%=+1", "FRED DTWEXBGS"),
        E.it("在岸人民币", f"{cny:.4f}", f"20日 {cny_chg:+.2f}%（正值=贬值）", -1 if cny_chg > 0.5 else 0 if cny_chg > -0.5 else 1,
             "人民币升值（变化为负）=+1；贬值>0.5%=-1", "CFETS 即期 / FRED 趋势"),
        E.it("美债10Y−2Y", f"{us10_2:.2f}pp", f"10Y {us10:.2f} / 2Y {us2:.2f}", 0 if us10_2 >= 0 else -1,
             "转正=0（正常化）；倒挂=-1（衰退定价）", "FRED T10Y2Y"),
    ]
    L2 = E.layer("L2", "经济周期·政策·外部约束", "定方向", 20, l2_items)

    L3 = E.layer("L3", "估值与预期差", "定性价比", 15, [
        E.it("沪深300股权风险溢价", f"{erp:.2f}pp", f"盈利收益率 {ey:.2f}% − 10Y {cn10:.2f}%", 1 if erp >= 5 else 0 if erp >= 3 else -1,
             "ERP≥5pp=+1（便宜）；3–5pp=0；<3pp=-1", "乐咕乐股/中债"),
        E.it("上证A股股息率−10Y国债", f"{dy_spread:.2f}pp", f"股息率 {dy:.2f}%", 1 if dy_spread >= 1 else 0 if dy_spread >= 0 else -1,
             "≥1pp=+1（高股息相对国债有吸引力）；0–1pp=0；<0=-1", "乐咕乐股/中债"),
        E.it("沪深300静态PE中位数", f"{pe_med:.2f}", f"20日 {pe_med_chg:+.2f}" if pe_med_chg is not None else "—", 0,
             "仅作定位参考：中位数上行而指数不涨=对前期集中度的“补偿”，不单独给分", "乐咕乐股（周更）",
             "老姚口径：补偿成立时抄底区间由16–19倍下移至15–18倍"),
    ])

    L4 = E.layer("L4", "资金方向（核心①）", "定趋势·定仓位", 30, [
        E.it("双创 vs 沪深300（20日）", f"{rs_cykc:+.1f}pp", f"创业板 {rs_cy:+.1f} / 科创50 {rs_kc:+.1f}", sc_rs(rs_cykc),
             "相对超额>+3pp=+2，0~+3pp=+1，-3~0=-1，<-3pp=-2", "新浪指数"),
        E.it("红利 vs 沪深300（20日）", f"{rs_hl:+.1f}pp", "防守端相对强弱", -1 if rs_hl > 2 else 0 if rs_hl > -2 else 1,
             "红利跑赢>2pp=-1（防守占优、进攻弱）；跑输>2pp=+1", "新浪指数"),
        E.it("中证1000 vs 沪深300（20日）", f"{rs_zz:+.1f}pp", "小盘/宽度", sc_rs(rs_zz),
             "同上；小盘相对强=宽度改善", "新浪指数"),
        E.it("融资余额", f"{rz:.2f}万亿", f"20日 {rz_chg:+.2f}%" if rz_chg is not None else "—",
             (2 if rz_chg > 2 else 1 if rz_chg > 0 else -1 if rz_chg > -2 else -2) if rz_chg is not None else 0,
             "20日增>2%=+2，0~2%=+1，-2~0=-1，<-2%=-2（杠杆去化）", "上交所"),
        E.it("两市成交额", f"{amt:.2f}万亿", "老姚反转阈值 1.65万亿", -1 if amt < 1.65 else 1,
             "≥1.65万亿=+1（增量资金）；<1.65万亿=-1（存量博弈）", "上交所/深交所"),
        E.it("成交额5日均/20日均", f"{amt5 / amt20:.2f}", f"5日均 {amt5:.2f} / 20日均 {amt20:.2f} 万亿", 1 if amt5 / amt20 > 1.05 else 0 if amt5 / amt20 > 0.95 else -1,
             ">1.05=+1（放量）；0.95–1.05=0；<0.95=-1（缩量）", "上交所/深交所"),
    ])

    l5_cn = [
        E.it("上证 vs 20日线", f"{s_sh['close']:.0f}", f"20日线 {s_sh['ma20']:.0f}", 1 if s_sh["close"] > s_sh["ma20"] else -1,
             "站上20日线=+1（解套线近似）；跌破=-1", "新浪指数"),
        E.it("上证 vs 60日线", f"{s_sh['close']:.0f}", f"60日线 {s_sh['ma60']:.0f}", 1 if s_sh["close"] > s_sh["ma60"] else -1,
             "站上60日线=+1；跌破=-1", "新浪指数"),
    ]
    if br_cn:
        adv_pct = br_cn["rise"] / max(1, br_cn["rise"] + br_cn["fall"]) * 100
        l5_cn += [
            E.it("A股涨跌家数", f"{br_cn['rise']} : {br_cn['fall']}", f"上涨占比 {adv_pct:.0f}%（平盘 {br_cn['flat']}）",
                 1 if adv_pct >= 60 else -1 if adv_pct < 40 else 0,
                 "上涨占比≥60%=+1（普涨赚钱效应）；40–60%=0；<40%=-1（亏钱效应）", br_cn.get("src", "财联社/东财")),
            E.it("A股涨停 / 跌停家数", f"{br_cn['zt']} : {br_cn['dt']}", f"炸板 {br_cn['zb']} 家 · 情绪热度 {br_cn['degree']}",
                 1 if (br_cn["zt"] >= 60 and br_cn["zt"] >= max(1, br_cn["dt"]) * 3) else -1 if (br_cn["dt"] >= 30 or br_cn["zt"] < 30) else 0,
                 "涨停≥60且涨跌停比≥3=+1（题材活跃）；跌停≥30或涨停<30=-1（情绪冰点/退潮）；其余0", br_cn.get("src", "财联社/东财")),
        ]
    l5_cn += [
        E.it("中证1000 20日回撤率", f"{s_zz['dd20']:.1f}%", "距20日高点", 1 if s_zz["dd20"] > -2 else 0 if s_zz["dd20"] > -5 else -1,
             "回撤<2%=+1（抗跌）；2–5%=0；>5%=-1", "新浪指数"),
        E.it("创业板 vs 上证（20日）", f"{rs_cy_sh:+.1f}pp", "风险偏好", sc_rs(rs_cy_sh),
             "成长跑赢=风险偏好回升→+1/+2；反之-1/-2", "新浪指数"),
        E.it("收盘价在枢轴区间的位置", f"{s_sh['close']:.0f}", cam_pos(s_sh)[1], cam_pos(s_sh)[0],
             "收于H3上方=+2；枢轴~H3=+1；枢轴~L3=-1；L3下方=-2（Camarilla）", "Camarilla 枢轴（前一日H/L/C）"),
    ]
    L5 = E.layer("L5", "情绪方向·技术（核心②）", "定方法·定买卖点", 20, l5_cn)

    layers = [L1, L2, L3, L4, L5]
    score = round(sum(l["score"] * l["weight"] for l in layers) / 100, 1)
    v = E.verdict(score)

    sleeves = [
        {"df": idx["创业板指"], "meta": {"name": "创业板指", "code": "399006", "style": "进攻"}},
        {"df": idx["科创50"], "meta": {"name": "科创50", "code": "000688", "style": "进攻"}},
        {"df": idx["中证1000"], "meta": {"name": "中证1000", "code": "000852", "style": "进攻"}},
        {"df": idx["中证500"], "meta": {"name": "中证500", "code": "000905", "style": "进攻"}},
        {"df": idx["沪深300"], "meta": {"name": "沪深300", "code": "000300", "style": "核心"}},
        {"df": idx["上证50"], "meta": {"name": "上证50", "code": "000016", "style": "核心"}},
        {"df": idx["上证红利"], "meta": {"name": "上证红利", "code": "000015", "style": "防守"}},
        {"df": idx["中证红利"], "meta": {"name": "中证红利", "code": "000922", "style": "防守"}},
    ]
    rows = E.rank_sleeves(idx["沪深300"], sleeves, score)
    bk = E.pack_buckets(rows, score)

    return {
        "code": "CN", "name": "A股", "flag": "CN",
        "bench": {"name": "上证指数", "code": "000001", **s_sh},
        "alt": [{"name": "沪深300", **s_hs}, {"name": "创业板指", **s_cy}, {"name": "科创50", **s_kc}, {"name": "中证1000", **s_zz}],
        "score": score, "verdict": v, "summary": E.summary_text(layers, score),
        "layers": layers, "sleeves": rows, "buckets": bk,
        "notes": [
            "国家队持仓：仅有季度/公告口径，未纳入日频打分，作为定性背景（当前为平准基金存量博弈）。",
            "PMI 同时接入国家统计局官方制造业 PMI（大中型与内需样本）与标普中国制造业 PMI（中小与出口样本），两者样本与发布日不同，并列对照。",
            "A股涨跌家数与涨跌停家数：采用财联社情绪接口为主、东财轻量指数概览+涨停池为备的双源互备方案。",
        ],
    }


# ---------------- 港股 ----------------
HK_IDX = {"恒生指数": "HSI", "恒生科技": "HSTECH", "国企指数": "HSCEI", "恒生消费": "HSCGSI",
          "恒生高股息": "HSHDYI", "恒生医疗": "HSHCI"}


def build_hk(shared):
    idx = {k: DF.sina_index_hk(v) for k, v in HK_IDX.items()}
    ah = DF.sina_index_hk("HSAHP")
    vhsi_df = DF.sina_index_hk("VHSI")
    val_hsi = DF.index_valuation("HKHSI")
    hk_ss = DF.hkex_short_selling()
    s_hsi = E.snap(idx["恒生指数"], "恒生指数")
    s_tech = E.snap(idx["恒生科技"], "恒生科技")
    s_cons = E.snap(idx["恒生消费"], "恒生消费")
    s_div = E.snap(idx["恒生高股息"], "恒生高股息")
    s_soe = E.snap(idx["国企指数"], "国企指数")

    hk = DF.hkma()
    rec = hk[0]
    hibor1m = float(rec.get("hibor_fixing_1m") or 0)
    hibor_on = float(rec.get("hibor_overnight") or 0)
    usdhkd = shared["usdhkd"]
    us10 = shared["us10"]
    nl = shared["netliq"]
    nfci = shared["nfci"]
    hy = shared["hy"]; hy_chg = shared["hy_chg"]
    pmi_now = shared["pmi_now"]; pmi_prev = shared["pmi_prev"]
    pmi_nbs_now = shared.get("pmi_nbs_now"); pmi_nbs_prev = shared.get("pmi_nbs_prev")
    m1 = shared["m1"]; m1_prev = shared["m1_prev"]
    cny_chg = shared["cny_chg"]

    south = DF.southbound()
    s5 = float(south["net"].iloc[-5:].sum()) if south is not None and len(south) >= 5 else (float(south["net"].sum()) if south is not None else None)
    s1 = float(south["net"].iloc[-1]) if south is not None else None
    s20 = float(south["net"].iloc[-20:].sum()) if south is not None and len(south) >= 20 else None

    ah_now = float(ah["close"].iloc[-1]); ah_chg = float(ah["close"].iloc[-1] - ah["close"].iloc[-21]) if len(ah) > 21 else None
    off200 = (s_hsi["close"] / float(idx["恒生指数"]["close"].iloc[-200:].mean()) - 1) * 100

    rs_tech = E.rs(idx["恒生科技"], idx["恒生指数"], 20)
    rs_div = E.rs(idx["恒生高股息"], idx["恒生指数"], 20)
    rs_cons = E.rs(idx["恒生消费"], idx["恒生指数"], 20)

    def sc_rs(x, a=3):
        return 2 if x > a else 1 if x > 0 else -1 if x > -a else -2

    wside = 7.85 - usdhkd
    L1 = E.layer("L1", "美元流动性·港元资金面", "定大环境", 25, [
        E.it("美联储净流动性", f"{nl['now']:.2f}万亿美元", f"4周 {nl['chg4w']:+.2f}万亿（{nl['date']}）" if nl else "—",
             1 if nl and nl["chg4w"] > 0.05 else -1 if nl and nl["chg4w"] < -0.05 else 0,
             "WALCL−TGA−RRP 4周扩张>0.05万亿=+1；收缩=-1", "FRED WALCL/WTREGEN/RRPONTSYD"),
        E.it("芝加哥金融条件指数 NFCI", f"{nfci:.3f}", "负值=宽松", 1 if nfci < -0.1 else -1 if nfci > 0.1 else 0,
             "<-0.1=+1；-0.1~0.1=0；>0.1=-1", "FRED NFCI（周更）"),
        E.it("美国高收益债利差", f"{hy:.2f}%", f"20日 {hy_chg:+.2f}pp" if hy_chg is not None else "—",
             (1 if hy < 4 else -1 if hy > 5 else 0) + (-1 if hy_chg and hy_chg > 0.2 else 1 if hy_chg and hy_chg < -0.2 else 0),
             "<4%=+1，4–5%=0，>5%=-1；20日走阔>0.2pp 再-1", "FRED BAMLH0A0HYM2"),
        E.it("美元/港元", f"{usdhkd:.4f}", f"距弱方保证 7.85 仅 {wside:.3f}", -2 if wside < 0.05 else -1 if wside < 0.15 else 1,
             "贴近7.85（<0.05）=-2：金管局收紧港元流动性；<0.15=-1；其余=+1", "FRED DEXHKUS/金管局"),
    ])

    l2_hk = []
    if pmi_nbs_now is not None and pmi_nbs_prev is not None:
        l2_hk.append(E.it(
            "中国制造业PMI（国家统计局）", f"{pmi_nbs_now:.1f}", f"前值 {pmi_nbs_prev:.1f}（{pmi_nbs_now - pmi_nbs_prev:+.1f}）",
            (1 if pmi_nbs_now >= 51 else 0 if pmi_nbs_now >= 50 else -1) + (-1 if pmi_nbs_now - pmi_nbs_prev <= -0.3 else 0),
            "≥51=+1，50–51=0，<50=-1；回落≥0.3 再-1（中资股内需盈利锚）", "国家统计局/东财数据中心"
        ))
    l2_hk += [
        E.it("中国制造业PMI（标普）", f"{pmi_now:.1f}", f"前值 {pmi_prev:.1f}", (1 if pmi_now >= 51 else 0 if pmi_now >= 50 else -1) + (-1 if pmi_now - pmi_prev <= -0.3 else 0),
             "≥51=+1，50–51=0，<50=-1；回落≥0.3 再-1（出口与民企锚）", "标普全球/财新 PMI"),
        E.it("中国M1同比", f"{m1:.1f}%", f"前值 {m1_prev:.1f}%", (1 if m1 >= 6 else 0 if m1 >= 4 else -1) + (-1 if m1 < m1_prev else 0),
             "≥6%=+1，4–6%=0，<4%=-1；回落再-1", "央行/新浪财经"),
        E.it("美债10Y", f"{us10:.2f}%", "港元资产折现率之锚", -1 if us10 > 4.5 else 1 if us10 < 3.5 else 0,
             ">4.5%=-1（折现率高）；3.5–4.5%=0；<3.5%=+1", "FRED DGS10"),
        E.it("HIBOR 1M − 美债10Y", f"{hibor1m - us10:.2f}pp", f"HIBOR 1M {hibor1m:.2f}%", 1 if hibor1m < us10 else -1,
             "港元融资成本低于美元=+1（利好本地估值）；高于美元=-1", "金管局/FRED"),
        E.it("人民币（USDCNY）", f"{shared['cny']:.4f}", f"20日 {cny_chg:+.2f}%（正=贬值）", -1 if cny_chg > 0.5 else 1 if cny_chg < -0.5 else 0,
             "人民币升值=+1（中资股盈利）；贬值>0.5%=-1", "外汇交易中心/FRED"),
    ]
    L2 = E.layer("L2", "中国基本面·港元利率", "定方向", 25, l2_hk)

    l3_hk = []
    if val_hsi and val_hsi.get("pe") and val_hsi.get("ey"):
        hk_erp = val_hsi["ey"] - us10
        l3_hk += [
            E.it("恒指 PE-TTM / 盈利收益率", f"{val_hsi['pe']:.2f} / {val_hsi['ey']:.2f}%",
                 f"十年分位 {val_hsi['pe_pct']:.1f}% · 股息率 {val_hsi['div_yield']:.2f}%",
                 1 if val_hsi["pe_pct"] < 30 else -1 if val_hsi["pe_pct"] > 70 else 0,
                 "十年PE分位<30%=+1（低估）；30–70%=0；>70%=-1（偏贵）", "蛋卷指数估值"),
            E.it("恒指风险溢价（EY−美债10Y）", f"{hk_erp:+.2f}pp",
                 f"盈利收益率 {val_hsi['ey']:.2f}% − 美债10Y {us10:.2f}%",
                 1 if hk_erp >= 5 else 0 if hk_erp >= 3 else -1,
                 "≥5pp=+1（高风险补偿）；3–5pp=0；<3pp=-1", "蛋卷估值/FRED"),
        ]
    l3_hk += [
        E.it("AH溢价指数", f"{ah_now:.1f}", f"20日 {ah_chg:+.1f}" if ah_chg is not None else "—", -1 if ah_chg is not None and ah_chg < -1 else 1 if ah_chg is not None and ah_chg > 1 else 0,
             "溢价收窄（A股相对H股变贵）=港股已完成修复→-1；扩大=+1（港股相对便宜）", "新浪 HSAHP"),
        E.it("恒指相对200日线偏离", f"{off200:+.1f}%", "定价充分度代理", -1 if off200 > 10 else 1 if off200 < -10 else 0,
             "偏离>+10%=-1（拥挤）；-10%~+10%=0；<-10%=+1（超跌）", "新浪指数"),
        E.it("恒指距52周高点", f"{s_hsi['off52']:.1f}%", f"52周高点 {s_hsi['hi52']:.0f}", -1 if s_hsi["off52"] > -5 else 1 if s_hsi["off52"] < -20 else 0,
             "距高点<5%=-1（定价充分）；<-20%=+1（深度回撤）", "新浪指数"),
    ]
    L3 = E.layer("L3", "估值与相对定价", "定性价比", 15, l3_hk)

    L4 = E.layer("L4", "资金方向（核心①）", "定趋势·定仓位", 20, [
        E.it("南向资金 5日累计", f"{s5:+.1f}亿" if s5 is not None else "—", f"当日 {s1:+.1f}亿" if s1 is not None else "—", 1 if s5 and s5 > 0 else -1 if s5 is not None else 0,
             "5日净流入=+1（南向是港股底层筹码）；净流出=-1", "东财沪深港通"),
        E.it("南向资金 20日累计", f"{s20:+.1f}亿" if s20 is not None else "—", "中期筹码方向", 1 if s20 and s20 > 0 else -1 if s20 is not None else 0,
             "20日净流入=+1；净流出=-1", "东财沪深港通"),
        E.it("恒生科技 vs 恒指（20日）", f"{rs_tech:+.1f}pp", "进攻端", sc_rs(rs_tech),
             "超额>+3pp=+2，0~3=+1，-3~0=-1，<-3=-2", "新浪指数"),
        E.it("恒生高股息 vs 恒指（20日）", f"{rs_div:+.1f}pp", "防守端", -1 if rs_div > 2 else 0 if rs_div > -2 else 1,
             "高股息跑赢>2pp=-1（防守占优）；跑输>2pp=+1", "新浪指数"),
        E.it("恒生消费 vs 恒指（20日）", f"{rs_cons:+.1f}pp", "消费/内需", sc_rs(rs_cons),
             "超额>+3pp=+2；0~3=+1；-3~0=-1；<-3=-2", "新浪指数"),
    ])

    l5_hk = [
        E.it("恒指 vs 20日线", f"{s_hsi['close']:.0f}", f"20日线 {s_hsi['ma20']:.0f}", 1 if s_hsi["close"] > s_hsi["ma20"] else -1,
             "站上20日线=+1；跌破=-1", "新浪指数"),
        E.it("恒指 vs 60日线", f"{s_hsi['close']:.0f}", f"60日线 {s_hsi['ma60']:.0f}", 1 if s_hsi["close"] > s_hsi["ma60"] else -1,
             "站上60日线=+1；跌破=-1", "新浪指数"),
    ]
    if vhsi_df is not None and len(vhsi_df) >= 2:
        vhsi_now = float(vhsi_df["close"].iloc[-1])
        vhsi_chg5 = float(vhsi_df["close"].iloc[-1] - vhsi_df["close"].iloc[-6]) if len(vhsi_df) >= 6 else 0.0
        l5_hk.append(E.it(
            "恒指波幅指数 VHSI", f"{vhsi_now:.2f}", f"5日 {vhsi_chg5:+.2f}",
            1 if vhsi_now < 18 else -1 if vhsi_now > 26 else 0,
            "<18=+1（隐含波动平静）；18–26=0；>26=-1（恐慌高波，只做左侧分批）", "新浪港股 VHSI"
        ))
    if hk_ss is not None and len(hk_ss) >= 1:
        ss_now = float(hk_ss["ratio"].iloc[-1])
        ss_ex = float(hk_ss["ratio_ex_etp"].iloc[-1])
        ss_ma5 = float(hk_ss["ratio"].iloc[-5:].mean())
        ss_date = str(hk_ss["date"].iloc[-1])[:10]
        l5_hk.append(E.it(
            "港股主板卖空成交占比", f"{ss_now:.1f}%", f"不含ETP {ss_ex:.1f}% · 近{min(5, len(hk_ss))}日均 {ss_ma5:.1f}%（{ss_date}）",
            1 if ss_now < 15 else -1 if ss_now > 20 else 0,
            "<15%=+1（空头压力轻）；15–20%=0；>20%=-1（卖空拥挤，短线压制但蕴含空头回补弹性）", "港交所每日证券行情日报"
        ))
    l5_hk += [
        E.it("恒指20日/60日实现波动率", f"{s_hsi['vol20']:.1f}% / {s_hsi['vol60']:.1f}%", f"比值 {s_hsi['vol20'] / s_hsi['vol60']:.2f}",
             -1 if s_hsi["vol20"] / s_hsi["vol60"] > 1.2 else 0,
             "短期波动/中期波动>1.2=-1（波动放大，只做T不持有）；否则0", "新浪指数（年化）"),
        E.it("恒生科技 20日回撤率", f"{s_tech['dd20']:.1f}%", "距20日高点", 1 if s_tech["dd20"] > -2 else 0 if s_tech["dd20"] > -5 else -1,
             "回撤<2%=+1；2–5%=0；>5%=-1", "新浪指数"),
        E.it("收盘价在枢轴区间的位置", f"{s_hsi['close']:.0f}", cam_pos(s_hsi)[1], cam_pos(s_hsi)[0],
             "收于H3上方=+2；枢轴~H3=+1；枢轴~L3=-1；L3下方=-2（Camarilla）", "Camarilla 枢轴"),
    ]
    L5 = E.layer("L5", "情绪方向·技术（核心②）", "定方法·定买卖点", 15, l5_hk)

    layers = [L1, L2, L3, L4, L5]
    score = round(sum(l["score"] * l["weight"] for l in layers) / 100, 1)
    v = E.verdict(score)

    sleeves = [
        {"df": idx["恒生科技"], "meta": {"name": "恒生科技", "code": "HSTECH", "style": "进攻"}},
        {"df": idx["恒生消费"], "meta": {"name": "恒生消费", "code": "HSCGSI", "style": "进攻"}},
        {"df": idx["恒生医疗"], "meta": {"name": "恒生医疗", "code": "HSHCI", "style": "进攻"}},
        {"df": idx["国企指数"], "meta": {"name": "国企指数", "code": "HSCEI", "style": "核心"}},
        {"df": idx["恒生高股息"], "meta": {"name": "恒生高股息", "code": "HSHDYI", "style": "防守"}},
    ]
    rows = E.rank_sleeves(idx["恒生指数"], sleeves, score)
    bk = E.pack_buckets(rows, score)

    return {
        "code": "HK", "name": "港股", "flag": "HK",
        "bench": {"name": "恒生指数", "code": "HSI", **s_hsi},
        "alt": [{"name": "恒生科技", **s_tech}, {"name": "国企指数", **s_soe}, {"name": "恒生消费", **s_cons}, {"name": "恒生高股息", **s_div}],
        "score": score, "verdict": v, "summary": E.summary_text(layers, score),
        "layers": layers, "sleeves": rows, "buckets": bk,
        "notes": [
            "恒生指数 PE/股息率/盈利收益率：已接入蛋卷全球指数估值接口，并以美债10Y为无风险锚计算恒指风险溢价（EY−美债10Y）。",
            "PMI 同时展示国家统计局官方制造业 PMI 与标普中国制造业 PMI。",
            "港股卖空成交占比直接解析香港交易所每日证券行情日报（d{YYMMDD}e.htm）官方汇总（区分含/不含 ETP）；VHSI 恒指波幅指数接入新浪港股日线。",
        ],
    }


# ---------------- 美股 ----------------
US_ETF = {"SPY": "SPY", "RSP": "RSP", "IWM": "IWM", "SOXX": "SOXX", "XLU": "XLU", "XLP": "XLP",
          "XLY": "XLY", "NVDA": "NVDA", "GLD": "GLD", "TLT": "TLT", "HYG": "HYG", "IEF": "IEF"}


def build_us(shared):
    idx = {"标普500": DF.sina_index_us(".INX"), "纳斯达克": DF.sina_index_us(".IXIC"), "纳指100": DF.sina_index_us(".NDX")}
    etf = {k: DF.sina_us_etf(v) for k, v in US_ETF.items()}
    val_spx = DF.index_valuation("SP500")
    pc_df = DF.cboe_putcall()
    cot_df = DF.cftc_sp500()
    s_spx = E.snap(idx["标普500"], "标普500")
    s_ixic = E.snap(idx["纳斯达克"], "纳指综合指数")
    s_ndx = E.snap(idx["纳指100"], "纳指100")

    us10 = shared["us10"]; us2 = shared["us2"]; us10_2 = shared["us10_2"]; us10_3m = shared["us10_3m"]
    real10 = shared["real10"]; real10_chg = shared["real10_chg"]
    hy = shared["hy"]; hy_chg = shared["hy_chg"]
    nfci = shared["nfci"]; nl = shared["netliq"]
    vix = shared["vix"]; vix3m = shared["vix3m"]; vix_chg = shared["vix_chg"]
    tp = shared["term_prem"]
    icsa4 = shared["icsa4"]; icsa4_prev = shared["icsa4_prev"]
    unrate = shared["unrate"]; unrate_prev = shared["unrate_prev"]
    indpro_yoy = shared["indpro_yoy"]
    dxy_chg = shared["dxy_chg"]

    def etf_rs(a, b, n=20):
        return E.rs(etf[a], etf[b], n)

    br, n200 = breadth200([idx["纳斯达克"]] + [etf[k] for k in ["SPY", "RSP", "IWM", "SOXX", "XLU", "XLP", "XLY", "NVDA", "GLD", "TLT", "HYG", "IEF"]])

    off200 = (s_spx["close"] / float(idx["标普500"]["close"].iloc[-200:].mean()) - 1) * 100
    ixic_ma200 = float(idx["纳斯达克"]["close"].iloc[-200:].mean())
    ixic_off200 = (s_ixic["close"] / ixic_ma200 - 1) * 100
    rs_ixic_spx = E.rs(idx["纳斯达克"], idx["标普500"], 20)
    vix_ratio = vix / vix3m if vix3m else None

    L1 = E.layer("L1", "流动性·信用条件", "定大环境", 20, [
        E.it("美联储净流动性", f"{nl['now']:.2f}万亿美元", f"4周 {nl['chg4w']:+.2f}万亿（{nl['date']}）" if nl else "—",
             1 if nl and nl["chg4w"] > 0.05 else -1 if nl and nl["chg4w"] < -0.05 else 0,
             "WALCL−TGA−RRP 4周扩张>0.05万亿=+1；收缩=-1", "FRED"),
        E.it("NFCI 金融条件", f"{nfci:.3f}", "负值=宽松", 1 if nfci < -0.1 else -1 if nfci > 0.1 else 0,
             "<-0.1=+1；-0.1~0.1=0；>0.1=-1", "FRED NFCI（周更）"),
        E.it("高收益债利差", f"{hy:.2f}%", f"20日 {hy_chg:+.2f}pp" if hy_chg is not None else "—",
             (1 if hy < 4 else -1 if hy > 5 else 0) + (-1 if hy_chg and hy_chg > 0.2 else 1 if hy_chg and hy_chg < -0.2 else 0),
             "<4%=+1，4–5%=0，>5%=-1；20日走阔>0.2pp 再-1", "FRED BAMLH0A0HYM2"),
        E.it("10Y TIPS 实际利率", f"{real10:.2f}%", f"20日 {real10_chg:+.2f}pp" if real10_chg is not None else "—",
             -1 if real10_chg and real10_chg > 0.15 else 1 if real10_chg and real10_chg < -0.15 else 0,
             "实际利率20日上行>0.15pp=-1（杀估值）；下行=+1", "FRED DFII10"),
    ])

    L2 = E.layer("L2", "盈利·利率·外部", "定方向", 30, [
        E.it("初请失业金4周均值", f"{icsa4 / 1000:.0f}千人", f"前值 {icsa4_prev / 1000:.0f}千人", -1 if icsa4 > icsa4_prev * 1.02 else 1 if icsa4 < icsa4_prev * 0.98 else 0,
             "4周均值上升>2%=-1（就业走弱）；下降=+1", "FRED ICSA（周更）"),
        E.it("失业率", f"{unrate:.1f}%", f"前值 {unrate_prev:.1f}%", -1 if unrate > unrate_prev + 0.1 else 1 if unrate < unrate_prev - 0.1 else 0,
             "上行>0.1pp=-1（周期转弱）；下行=+1", "FRED UNRATE（月更）"),
        E.it("工业产出同比", f"{indpro_yoy:+.1f}%", "同比", 1 if indpro_yoy > 1.5 else 0 if indpro_yoy > 0 else -1,
             ">1.5%=+1；0–1.5%=0；<0=-1", "FRED INDPRO（月更）"),
        E.it("美债10Y−2Y", f"{us10_2:.2f}pp", f"10Y {us10:.2f} / 2Y {us2:.2f} / 10Y−3M {us10_3m:.2f}", 0 if us10_2 >= 0 else -1,
             "转正=0（正常化）；倒挂=-1（衰退定价）", "FRED T10Y2Y/T10Y3M"),
        E.it("10Y期限溢价", f"{tp:.2f}pp", "THREEFYTP10", -1 if tp > 0.8 else 0,
             ">0.8pp=-1（长端利率由财政/供给驱动，压估值）；否则0", "FRED THREEFYTP10"),
        E.it("美元指数（广义）", f"{shared['dxy']:.1f}", f"20日 {dxy_chg:+.2f}%", -1 if dxy_chg > 0.5 else 1 if dxy_chg < -0.5 else 0,
             "走强>0.5%=-1（压 multinational 盈利与风险资产）；走弱=+1", "FRED DTWEXBGS"),
    ])

    l3_us = []
    if val_spx and val_spx.get("pe") and val_spx.get("ey"):
        us_erp = val_spx["ey"] - us10
        l3_us += [
            E.it("标普500 PE-TTM / 盈利收益率", f"{val_spx['pe']:.2f} / {val_spx['ey']:.2f}%",
                 f"十年分位 {val_spx['pe_pct']:.1f}% · 股息率 {val_spx['div_yield']:.2f}%",
                 1 if val_spx["pe"] < 18 else -1 if val_spx["pe"] > 24 else 0,
                 "PE<18=+1（便宜）；18–24=0；>24=-1（估值偏贵）", "蛋卷指数估值"),
            E.it("标普500 股权风险溢价 ERP", f"{us_erp:+.2f}pp",
                 f"盈利收益率 {val_spx['ey']:.2f}% − 美债10Y {us10:.2f}%",
                 1 if us_erp >= 1.5 else 0 if us_erp >= 0 else -1,
                 "≥1.5pp=+1；0–1.5pp=0；<0pp=-1（ERP倒挂，无风险利率高于盈利收益率）", "蛋卷估值/FRED"),
        ]
    l3_us += [
        E.it("标普500距52周高点", f"{s_spx['off52']:.1f}%", f"52周高点 {s_spx['hi52']:.0f}", -1 if s_spx["off52"] > -3 else 1 if s_spx["off52"] < -15 else 0,
             "距高点<3%=-1（定价充分）；<-15%=+1（深度回撤）", "新浪指数"),
        E.it("纳指综合指数距52周高点", f"{s_ixic['off52']:.1f}%", f"52周高 {s_ixic['hi52']:.0f} · 200日偏离 {ixic_off200:+.1f}%",
             -1 if s_ixic["off52"] > -3 else 1 if s_ixic["off52"] < -15 else 0,
             "距高点<3%=-1（成长定价充分）；<-15%=+1（成长深度回撤）", "新浪指数 .IXIC"),
        E.it("标普500相对200日线偏离", f"{off200:+.1f}%", "定价充分度代理", -1 if off200 > 10 else 1 if off200 < -10 else 0,
             "偏离>+10%=-1（拥挤）；-10%~+10%=0；<-10%=+1", "新浪指数"),
        E.it("实际利率 vs 60日均", f"{real10:.2f}%", f"60日均 {shared['real10_ma60']:.2f}%", -1 if real10 > shared["real10_ma60"] + 0.15 else 1 if real10 < shared["real10_ma60"] - 0.15 else 0,
             "高于60日均0.15pp以上=-1（分母端压制）；反之+1", "FRED DFII10"),
        E.it("高收益债利差 vs 60日均", f"{hy:.2f}%", f"60日均 {shared['hy_ma60']:.2f}%", -1 if hy > shared["hy_ma60"] + 0.3 else 1 if hy < shared["hy_ma60"] - 0.3 else 0,
             "高于60日均0.3pp=-1（信用风险补偿走阔）；反之+1", "FRED"),
    ]
    L3 = E.layer("L3", "估值与拥挤度", "定性价比", 20, l3_us)

    l4_us = [
        E.it("纳指综合 vs 标普500（20日）", f"{rs_ixic_spx:+.1f}pp", "科技成长主线 vs 大盘",
             2 if rs_ixic_spx > 3 else 1 if rs_ixic_spx > 0 else -1 if rs_ixic_spx > -3 else -2,
             "纳指综合跑赢>3pp=+2（成长进攻占优）；0~3=+1；-3~0=-1；<-3=-2", "新浪指数 .IXIC/.INX"),
        E.it("RSP/SPY（20日）", f"{etf_rs('RSP', 'SPY'):+.1f}pp", "等权 vs 市值加权", 2 if etf_rs("RSP", "SPY") > 2 else 1 if etf_rs("RSP", "SPY") > 0 else -1 if etf_rs("RSP", "SPY") > -2 else -2,
             "等权跑赢>2pp=+2（宽度改善）；跑输>2pp=-2（指数靠权重）", "新浪ETF"),
        E.it("IWM/SPY（20日）", f"{etf_rs('IWM', 'SPY'):+.1f}pp", "小盘 vs 大盘", 2 if etf_rs("IWM", "SPY") > 3 else 1 if etf_rs("IWM", "SPY") > 0 else -1 if etf_rs("IWM", "SPY") > -3 else -2,
             "小盘跑赢>3pp=+2；0~3=+1；-3~0=-1；<-3=-2", "新浪ETF"),
        E.it("SOXX/SPY（20日）", f"{etf_rs('SOXX', 'SPY'):+.1f}pp", "半导体 vs 标普", 2 if etf_rs("SOXX", "SPY") > 3 else 1 if etf_rs("SOXX", "SPY") > 0 else -1 if etf_rs("SOXX", "SPY") > -3 else -2,
             "主权重（算力链）相对强弱，同上映射", "新浪ETF"),
        E.it("XLU/SPY（20日）", f"{etf_rs('XLU', 'SPY'):+.1f}pp", "公用事业 vs 标普", -1 if etf_rs("XLU", "SPY") > 1 else 1 if etf_rs("XLU", "SPY") < -1 else 0,
             "防守跑赢>1pp=-1（避险）；跑输>1pp=+1", "新浪ETF"),
        E.it("XLY/XLP（20日）", f"{etf_rs('XLY', 'XLP'):+.1f}pp", "可选 vs 必需消费", 1 if etf_rs("XLY", "XLP") > 1 else -1 if etf_rs("XLY", "XLP") < -1 else 0,
             "可选跑赢>1pp=+1（经济热度）；跑输=-1", "新浪ETF"),
        E.it("NVDA vs 200日线", f"{etf['NVDA']['close'].iloc[-1]:.0f}", f"200日线 {etf['NVDA']['close'].iloc[-200:].mean():.0f}", 1 if etf["NVDA"]["close"].iloc[-1] > etf["NVDA"]["close"].iloc[-200:].mean() else -1,
             "风向标个股站上200日线=+1；跌破=-1", "新浪ETF"),
    ]
    if cot_df is not None and len(cot_df) >= 1:
        am_now = float(cot_df["am_net"].iloc[-1])
        lev_now = float(cot_df["lev_net"].iloc[-1])
        am_chg4w = float(cot_df["am_net"].iloc[-1] - cot_df["am_net"].iloc[-5]) if len(cot_df) >= 5 else 0.0
        cot_date = str(cot_df["date"].iloc[-1])[:10]
        l4_us.append(E.it(
            "CFTC 标普500期货仓位", f"资管 {am_now:+.1f}%", f"4周 {am_chg4w:+.1f}pp · 杠杆基金 {lev_now:+.1f}%（{cot_date}）",
            1 if am_chg4w > 1.0 else -1 if am_chg4w < -2.0 else 0,
            "资管机构净多占总持仓4周上升>1pp=+1（机构加仓）；下降>2pp=-1；否则0", "CFTC COT 周报"
        ))
    L4 = E.layer("L4", "资金方向·市场宽度（核心①）", "定趋势·定仓位", 15, l4_us)

    l5_us = [
        E.it("VIX", f"{vix:.2f}", f"5日 {vix_chg:+.2f}", -1 if vix > 22 else 1 if vix < 16 else 0,
             "<16=+1（低波动）；16–22=0；>22=-1（高波动，方向性赔率一般）", "CBOE"),
        E.it("VIX / VIX3M", f"{vix_ratio:.2f}", "期限结构", -1 if vix_ratio > 1 else 1,
             "<1（正向结构/平静）=+1；>1（倒挂/恐慌）= -1 且属于逆向观察位", "CBOE"),
    ]
    if pc_df is not None and len(pc_df) >= 1:
        pc_tot = float(pc_df["total"].iloc[-1])
        pc_eq = float(pc_df["equity"].iloc[-1]) if pd.notna(pc_df["equity"].iloc[-1]) else 0.0
        pc_ma5 = float(pc_df["total"].iloc[-5:].mean())
        pc_date = str(pc_df["date"].iloc[-1])[:10]
        l5_us.append(E.it(
            "CBOE Put/Call 比", f"{pc_tot:.2f}", f"个股P/C {pc_eq:.2f} · 近{min(5, len(pc_df))}日均 {pc_ma5:.2f}（{pc_date}）",
            -1 if pc_tot > 1.05 else 0 if pc_tot < 0.70 else 1,
            "Total P/C 0.70–1.05=+1（情绪均衡）；>1.05=-1（买Put避险升温，兼作逆向低吸参考）；<0.70=0（看涨期权偏拥挤）", "CBOE 官方每日统计"
        ))
    l5_us += [
        E.it("标普500 vs 20日线", f"{s_spx['close']:.0f}", f"20日线 {s_spx['ma20']:.0f}", 1 if s_spx["close"] > s_spx["ma20"] else -1,
             "站上20日线=+1；跌破=-1", "新浪指数"),
        E.it("标普500 vs 200日线", f"{s_spx['close']:.0f}", f"200日线 {float(idx['标普500']['close'].iloc[-200:].mean()):.0f}", 1 if s_spx["close"] > float(idx["标普500"]["close"].iloc[-200:].mean()) else -1,
             "站上200日线=+1；跌破=-1", "新浪指数"),
        E.it("纳指综合指数 vs 20日线", f"{s_ixic['close']:.0f}", f"20日线 {s_ixic['ma20']:.0f}", 1 if s_ixic["close"] > s_ixic["ma20"] else -1,
             "站上20日线=+1（科技短期情绪企稳）；跌破=-1", "新浪指数 .IXIC"),
        E.it("纳指综合指数 vs 200日线", f"{s_ixic['close']:.0f}", f"200日线 {ixic_ma200:.0f}", 1 if s_ixic["close"] > ixic_ma200 else -1,
             "站上200日线=+1（中期趋势完好）；跌破=-1", "新浪指数 .IXIC"),
        E.it("纳指综合指数 20日回撤率", f"{s_ixic['dd20']:.1f}%", "距20日高点", 1 if s_ixic["dd20"] > -2 else 0 if s_ixic["dd20"] > -5 else -1,
             "回撤<2%=+1（抗跌）；2–5%=0；>5%=-1", "新浪指数 .IXIC"),
        E.it("观察池站上200日线比例", f"{br:.0f}%", f"{n200} 只指数/ETF/个股", 1 if br > 70 else -1 if br < 30 else 0,
             ">70%=+1（宽度健康）；30–70%=0；<30%=-1", "自算（13只）"),
        E.it("收盘价在枢轴区间的位置", f"{s_spx['close']:.0f}", cam_pos(s_spx)[1], cam_pos(s_spx)[0],
             "收于H3上方=+2；枢轴~H3=+1；枢轴~L3=-1；L3下方=-2（Camarilla）", "Camarilla 枢轴"),
    ]
    L5 = E.layer("L5", "情绪方向·技术（核心②）", "定方法·定买卖点", 15, l5_us)

    layers = [L1, L2, L3, L4, L5]
    score = round(sum(l["score"] * l["weight"] for l in layers) / 100, 1)
    v = E.verdict(score)

    sleeves = [
        {"df": idx["纳斯达克"], "meta": {"name": "纳指综合指数 IXIC", "code": "IXIC", "style": "成长核心"}},
        {"df": idx["纳指100"], "meta": {"name": "纳指100 NDX", "code": "NDX", "style": "大盘科技"}},
        {"df": etf["SOXX"], "meta": {"name": "半导体 SOXX", "code": "SOXX", "style": "进攻"}},
        {"df": etf["NVDA"], "meta": {"name": "英伟达 NVDA", "code": "NVDA", "style": "进攻"}},
        {"df": etf["IWM"], "meta": {"name": "小盘 IWM", "code": "IWM", "style": "进攻"}},
        {"df": etf["RSP"], "meta": {"name": "等权 RSP", "code": "RSP", "style": "进攻"}},
        {"df": etf["XLY"], "meta": {"name": "可选消费 XLY", "code": "XLY", "style": "周期"}},
        {"df": etf["XLP"], "meta": {"name": "必需消费 XLP", "code": "XLP", "style": "防守"}},
        {"df": etf["XLU"], "meta": {"name": "公用事业 XLU", "code": "XLU", "style": "防守"}},
        {"df": etf["GLD"], "meta": {"name": "黄金 GLD", "code": "GLD", "style": "避险"}},
        {"df": etf["TLT"], "meta": {"name": "长债 TLT", "code": "TLT", "style": "避险"}},
    ]
    rows = E.rank_sleeves(etf["SPY"], sleeves, score)
    bk = E.pack_buckets(rows, score)

    return {
        "code": "US", "name": "美股", "flag": "US",
        "bench": {"name": "标普500", "code": "SPX", **s_spx},
        "alt": [{"name": "纳指综合指数", "code": "IXIC", **s_ixic}, {"name": "纳指100", "code": "NDX", **s_ndx},
                {"name": "罗素2000(IWM)", "code": "IWM", **E.snap(etf["IWM"], "IWM")}, {"name": "半导体(SOXX)", "code": "SOXX", **E.snap(etf["SOXX"], "SOXX")}],
        "score": score, "verdict": v, "summary": E.summary_text(layers, score),
        "layers": layers, "sleeves": rows, "buckets": bk,
        "notes": [
            "标普500 PE-TTM / 盈利收益率 / ERP：已接入蛋卷全球指数估值接口，与美债10Y计算股权风险溢价（EY−美债10Y）。",
            "期权与衍生品真实仓位：CBOE 每日 Put/Call 比接入 CBOE 官方统计 JSON；机构期货头寸接入美国 CFTC 官方 COT 周报（E-mini S&P 500 资管机构与杠杆基金净仓位）。",
            "未接入说明：NAAIM 仓位指数自 2026-08-01 起转为付费订阅（公开端滞后3个月），AAII 官网反爬（403），高盛/野村等 CTA 仓位属卖方私有模型，均未用其他指标冒充。",
        ],
    }
