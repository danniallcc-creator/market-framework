# -*- coding: utf-8 -*-
"""数据源清单：每个字段用到的免费 API 端点、参数、更新频率与本次抓取状态。"""

SOURCES = [
    {"id": "S1", "name": "新浪财经 · A股指数历史", "api": "https://finance.sina.com.cn/realstock/company/{symbol}/hisdata/klc_kl.js",
     "params": "symbol=sh000001 / sh000300 / sh000016 / sh000905 / sh000852 / sz399006 / sh000688 / sh000015 / sh000922",
     "covers": "上证指数、沪深300、上证50、中证500、中证1000、创业板指、科创50、上证红利、中证红利的日线 OHLC", "freq": "日频（收盘后）", "key": "免 Key",
     "keys": ["cn_sh000001", "cn_sh000300", "cn_sh000016", "cn_sh000905", "cn_sh000852", "cn_sz399006", "cn_sh000688", "cn_sh000015", "cn_sh000922"]},
    {"id": "S2", "name": "新浪财经 · 港股指数历史", "api": "https://finance.sina.com.cn/stock/hkstock/{symbol}/klc2_kl.js",
     "params": "symbol=HSI / HSTECH / HSCEI / HSCGSI / HSHDYI / HSHCI / HSAHP / VHSI",
     "covers": "恒生指数、恒生科技、国企指数、恒生消费、恒生高股息、恒生医疗、AH溢价指数、恒指波幅指数（VHSI）", "freq": "日频（收盘后）", "key": "免 Key",
     "keys": ["hk_HSI", "hk_HSTECH", "hk_HSCEI", "hk_HSCGSI", "hk_HSHDYI", "hk_HSHCI", "hk_HSAHP", "hk_VHSI"]},
    {"id": "S3", "name": "新浪财经 · 美股指数与 ETF", "api": "https://finance.sina.com.cn/staticdata/us/{symbol}",
     "params": "symbol=.INX / .IXIC / .NDX / SPY / RSP / IWM / SOXX / XLU / XLP / XLY / NVDA / GLD / TLT / HYG / IEF",
     "covers": "标普500、纳指综合指数（.IXIC）、纳指100（.NDX）及观察池 ETF/个股日线", "freq": "日频（美股收盘后）", "key": "免 Key",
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
    {"id": "S15", "name": "国家统计局官方 PMI（东财数据中心同步）", "api": "https://datacenter-web.eastmoney.com/api/data/v1/get?reportName=RPT_ECONOMY_PMI",
     "params": "columns=REPORT_DATE,MAKE_INDEX,NMAKE_INDEX&pageSize=60",
     "covers": "国家统计局官方制造业 PMI、非制造业商务活动指数", "freq": "月频", "key": "免 Key",
     "keys": ["cn_pmi_nbs"]},
    {"id": "S16", "name": "蛋卷基金 · 全球指数估值", "api": "https://danjuanfunds.com/djapi/index_eva/dj ； /pe_history/{code}?day=5y",
     "params": "index_code=HKHSI（恒生指数）/ SP500（标普500）",
     "covers": "恒生指数与标普500 的 PE-TTM、盈利收益率（1/PE）、十年分位、PB、股息率及5年PE序列", "freq": "日频", "key": "免 Key",
     "keys": ["val_HKHSI", "val_SP500"]},
    {"id": "S17", "name": "香港交易所 HKEX · 每日证券行情日报", "api": "https://www.hkex.com.hk/eng/stat/smstat/dayquot/d{YYMMDD}e.htm",
     "params": "HTTP Range: bytes=-550000（拉取尾部卖空成交汇总表）",
     "covers": "港股主板卖空成交总额、市场总成交额、卖空成交占比（含/不含 ETP）", "freq": "日频（港股收盘后）", "key": "免 Key",
     "keys": ["hk_short"]},
    {"id": "S18", "name": "CBOE · 每日市场期权统计", "api": "https://cdn.cboe.com/data/us/options/market_statistics/daily/{YYYY-MM-DD}_daily_options",
     "params": "最近交易日 JSON（ratios）",
     "covers": "CBOE Total Put/Call、Equity Put/Call、Index Put/Call、SPX Put/Call", "freq": "日频（美股收盘后）", "key": "免 Key",
     "keys": ["cboe_pc"]},
    {"id": "S19", "name": "美国商品期货交易委员会 CFTC · COT 周报", "api": "https://www.cftc.gov/dea/newcot/FinFutWk.txt ； /files/dea/history/fut_fin_txt_{YYYY}.zip",
     "params": "Contract Code=13874A（CME E-mini S&P 500）",
     "covers": "标普500期货资管机构（Asset Manager）与杠杆基金（Leveraged Funds）净仓位占总持仓比例", "freq": "周频（周五美东发布）", "key": "免 Key",
     "keys": ["cftc_sp500"]},
    {"id": "S20", "name": "财联社 / 东方财富（双源互备）· A股市场宽度与涨跌停", "api": "https://x-quote.cls.cn/v2/quote/a/stock/emotion ； 备用 push2.eastmoney.com/api/qt/ulist.np/get + push2ex/getTopicZTPool",
     "params": "全市场涨跌分布 + 涨跌停股池（单次请求免翻页）",
     "covers": "A股上涨/下跌/平盘家数、涨停家数（剔除ST）、跌停家数、炸板数与市场热度", "freq": "日频（收盘后）", "key": "免 Key",
     "keys": ["cn_breadth"]},
]

NOT_CONNECTED = [
    {"name": "AAII 散户情绪 / NAAIM 主动管理人仓位 / 卖方 CTA 模型仓位",
     "api": "naaim.org（2026-08 起转付费订阅，公开端滞后3个月）；aaii.com（403 反爬拦截）；高盛/野村 CTA 模型（投行私有量化估算）",
     "why": "该三项确无免费实时公开接口；美股期权与机构真实衍生品仓位已改由免费的 CBOE 每日 Put/Call JSON（S18）与美国 CFTC 官方 COT 期货持仓周报（S19）接入，不用代理指标冒充私有模型"},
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
