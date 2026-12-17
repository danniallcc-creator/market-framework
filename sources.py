# -*- coding: utf-8 -*-
"""数据源清单：每个字段用到的免费 API 端点、参数、更新频率与本次抓取状态。"""

SOURCES = [
    {"id": "S1", "name": "新浪财经 · A股指数历史", "api": "https://finance.sina.com.cn/realstock/company/{symbol}/hisdata/klc_kl.js",
     "params": "symbol=sh000001 / sh000300 / sh000016 / sh000905 / sh000852 / sz399006 / sh000688 / sh000015 / sh000922",
     "covers": "上证指数、沪深300、上证50、中证500、中证1000、创业板指、科创50、上证红利、中证红利的日线 OHLC", "freq": "日频（收盘后）", "key": "免 Key",
     "keys": ["cn_sh000001", "cn_sh000300", "cn_sh000016", "cn_sh000905", "cn_sh000852", "cn_sz399006", "cn_sh000688", "cn_sh000015", "cn_sh000922"]},
    {"id": "S2", "name": "新浪财经 · 港股指数历史", "api": "https://finance.sina.com.cn/stock/hkstock/{symbol}/klc2_kl.js",
     "params": "symbol=HSI / HSTECH / HSCEI / HSCGSI / HSHDYI / HSHCI / HSAHP",
     "covers": "恒生指数、恒生科技、国企指数、恒生消费、恒生高股息、恒生医疗、AH溢价指数", "freq": "日频（收盘后）", "key": "免 Key",
     "keys": ["hk_HSI", "hk_HSTECH", "hk_HSCEI", "hk_HSCGSI", "hk_HSHDYI", "hk_HSHCI", "hk_HSAHP"]},
    {"id": "S3", "name": "新浪财经 · 美股指数与 ETF", "api": "https://finance.sina.com.cn/staticdata/us/{symbol}",
     "params": "symbol=.INX / .IXIC / .NDX / SPY / RSP / IWM / SOXX / XLU / XLP / XLY / NVDA / GLD / TLT / HYG / IEF",
     "covers": "标普500、纳斯达克、纳指100 及观察池 ETF/个股日线", "freq": "日频（美股收盘后）", "key": "免 Key",
     "keys": ["us_INX", "us_IXIC", "us_NDX", "usetf_SPY", "usetf_RSP", "usetf_IWM", "usetf_SOXX", "usetf_XLU", "usetf_XLP", "usetf_XLY", "usetf_NVDA", "usetf_GLD", "usetf_TLT", "usetf_HYG", "usetf_IEF"]},
    {"id": "S4", "name": "FRED（圣路易斯联储）", "api": "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}",
     "params": "series=DGS10 / DGS2 / T10Y2Y / T10Y3M / DFII10 / BAMLH0A0HYM2 / DTWEXBGS / WALCL / WTREGEN / RRPONTSYD / NFCI / ICSA / UNRATE / INDPRO / THREEFYTP10 / DEXCHUS / DEXHKUS",
     "covers": "美债10Y/2Y、期限利差、10Y TIPS 实际利率、高收益债利差、广义美元指数、美联储资产负债表/TGA/逆回购（净流动性）、金融条件、初请、失业率、工业产出、期限溢价、美元兑人民币/港元", "freq": "日/周/月频", "key": "免 Key",
     "keys": ["fred_DGS10", "fred_DGS2", "fred_T10Y2Y", "fred_T10Y3M", "fred_DFII10", "fred_BAMLH0A0HYM2", "fred_DTWEXBGS", "fred_WALCL", "fred_WTREGEN", "fred_RRPONTSYD", "fred_NFCI", "fred_ICSA", "fred_UNRATE", "fred_INDPRO", "fred_THREEFYTP10", "fred_DEXCHUS", "fred_DEXHKUS"]},
    {"id": "S5", "name": "CBOE 波动率指数", "api": "https://cdn.cboe.com/api/global/us_indices/daily_prices/{symbol}_History.csv",
     "params": "symbol=VIX / VIX3M", "covers": "VIX、VIX3M（算 VIX/VIX3M 期限结构）", "freq": "日频（美股收盘后）", "key": "免 Key",
     "keys": ["cboe_VIX", "cboe_VIX3M"]},
    {"id": "S6", "name": "香港金管局 HKMA", "api": "https://api.hkma.gov.hk/public/market-data-and-statistics/daily-monetary-statistics/daily-figures-interbank-liquidity",
     "params": "pagesize=10&sortby=end_of_date&sortorder=desc",
     "covers": "HIBOR 隔夜/1M、美元兑港元、弱方/强方兑换保证、总结余", "freq": "日频（港股收盘后）", "key": "免 Key",
     "keys": ["hkma"]},
    {"id": "S7", "name": "中债估值中心（中国债券信息网）", "api": "https://yield.chinabond.com.cn/cbweb-pbc-web/pbc/historyQuery",
     "params": "startDate / endDate，曲线=中债国债收益率曲线",
     "covers": "中国国债 3Y / 10Y 收益率、期限利差", "freq": "日频", "key": "免 Key",
     "keys": ["cn_bond"]},
    {"id": "S8", "name": "乐咕乐股", "api": "https://legulegu.com/api/stockdata/index-basic-pe ； https://legulegu.com/api/stockdata/guxilv",
     "params": "index=沪深300；symbol=上证A股",
     "covers": "沪深300 PE（静态/滚动/中位数）、上证A股股息率", "freq": "日频（部分周更）", "key": "免 Key",
     "keys": ["cn_pe", "cn_div"]},
    {"id": "S9", "name": "上海证券交易所", "api": "https://query.sse.com.cn/commonQuery.do（成交） ； https://query.sse.com.cn/marketdata/tradedata/queryMargin.do（两融）",
     "params": "date=YYYYMMDD；start_date / end_date",
     "covers": "沪市股票成交金额、融资余额", "freq": "日频", "key": "免 Key",
     "keys": ["cn_turnover", "cn_margin"]},
    {"id": "S10", "name": "深圳证券交易所", "api": "http://www.szse.cn/api/report/ShowReport",
     "params": "SHOWTYPE=JSON&CATALOGID=1803_sczm&TABKEY=tab1&txtQueryDate=YYYY-MM-DD",
     "covers": "深市股票成交金额（与沪市合计为两市成交额）", "freq": "日频", "key": "免 Key",
     "keys": ["cn_turnover"]},
    {"id": "S11", "name": "东方财富 · 沪深港通", "api": "https://datacenter-web.eastmoney.com/api/data/v1/get?reportName=RPT_MUTUAL_QUOTA",
     "params": "sortColumns=TRADE_DATE&sortTypes=-1（历史净买额）；备用：沪深港通资金流向汇总接口",
     "covers": "南向资金（港股通）每日净买入", "freq": "日频", "key": "免 Key",
     "keys": ["hk_south"]},
    {"id": "S12", "name": "新浪财经 · 宏观数据", "api": "https://quotes.sina.cn/mac/api/jsonp_v3.php/.../MacPage_Service.get_pagedata",
     "params": "M1 / M2 同比",
     "covers": "中国 M1、M2 同比", "freq": "月频", "key": "免 Key",
     "keys": ["cn_money"]},
    {"id": "S13", "name": "标普全球 / 财新 PMI", "api": "https://yun.ccxe.com.cn/dataindices/indices",
     "params": "制造业 PMI",
     "covers": "中国制造业 PMI（标普中国口径，原财新 PMI）", "freq": "月频", "key": "免 Key",
     "keys": ["cn_pmi"]},
    {"id": "S14", "name": "中国外汇交易中心 CFETS", "api": "https://www.chinamoney.com.cn/english/mkdatapfx/",
     "params": "USD/CNY 即期买卖报价",
     "covers": "在岸人民币即期汇率", "freq": "日频", "key": "免 Key",
     "keys": ["usdcny"]},
]

NOT_CONNECTED = [
    {"name": "国家统计局官方制造业 PMI", "api": "https://data.stats.gov.cn/easyquery.htm", "why": "接口对本机 IP 返回 403，需浏览器环境/签名；当前用标普中国 PMI 替代（样本偏中小与出口）"},
    {"name": "恒生指数 / 标普500 的 PE、盈利收益率", "api": "—", "why": "免费源无稳定接口（恒生指数公司、S&P DJI 均为授权数据）；估值层改用 AH 溢价、200日线偏离、实际利率与信用利差代理"},
    {"name": "港股卖空成交占比 / VHSI", "api": "https://www.hkex.com.hk 卖空统计（需爬取报表）", "why": "无稳定 JSON 接口，暂用实现波动率与回撤率替代"},
    {"name": "CBOE Put/Call、AAII/NAAIM 仓位、CTA 仓位", "api": "https://cdn.cboe.com/api/global/us_indices/daily_prices/（仅指数）", "why": "无免费日频序列；情绪层用 VIX 期限结构与 200 日线宽度替代"},
    {"name": "A股涨停家数 / 涨跌家数", "api": "东方财富 push2 行情接口", "why": "本机 IP 被限流；用中证1000 相对强弱与回撤率替代"},
]


def _bj(ts):
    import datetime as dt
    from zoneinfo import ZoneInfo
    return dt.datetime.fromtimestamp(ts, ZoneInfo("Asia/Shanghai")).strftime("%m-%d %H:%M")


def status(status_map):
    """按本次抓取结果给每个数据源打状态"""
    out = []
    for s in SOURCES:
        stale = [k for k in s["keys"] if status_map.get(k, {}).get("stale")]
        never = [k for k in s["keys"] if k not in status_map]
        if never and not stale:
            st = "未取到"
        elif stale:
            st = "回退缓存"
        else:
            st = "正常"
        items = []
        for k in s["keys"]:
            v = status_map.get(k)
            ok = bool(v) and not v.get("stale")
            ts = v.get("ts") if v else None
            items.append({"k": k, "ok": ok,
                          "ts": _bj(ts) if ts else None,
                          "err": (v or {}).get("err") or (None if v else "本次未请求到")})
        out.append({**{k: v for k, v in s.items() if k != "keys"}, "status": st, "items": items,
                    "stale_n": len(stale), "total": len(s["keys"]), "stale_keys": stale})
    return out
