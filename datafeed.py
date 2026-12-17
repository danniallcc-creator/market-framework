# -*- coding: utf-8 -*-
"""数据抓取层：带本地缓存与失败回退。
所有抓取函数返回 pandas.DataFrame / dict，失败时回退到 cache 中最近一次成功结果并标记 stale。
"""
import os, json, time, io, datetime as dt
import pandas as pd
import requests

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, "cache")
os.makedirs(CACHE, exist_ok=True)
TTL = int(os.environ.get("CACHE_TTL_HOURS", "4")) * 3600

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
_status = {}


def _cp(key):
    return os.path.join(CACHE, key + ".json")


def _read_cache(key):
    p = _cp(key)
    if not os.path.exists(p):
        return None
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def cached(key, fn, force=False, ttl=TTL):
    """fn() -> jsonable object. 命中未过期缓存直接返回；失败回退旧缓存。"""
    c = _read_cache(key)
    if c and not force and time.time() - c.get("ts", 0) < ttl:
        _status[key] = {"stale": False, "cached": True, "ts": c["ts"], "err": None}
        return c["data"]
    try:
        data = fn()
        with open(_cp(key), "w", encoding="utf-8") as f:
            json.dump({"ts": time.time(), "data": data}, f, ensure_ascii=False)
        _status[key] = {"stale": False, "cached": False, "ts": time.time(), "err": None}
        return data
    except Exception as e:
        if c:
            _status[key] = {"stale": True, "cached": True, "ts": c["ts"], "err": str(e)[:200]}
            return c["data"]
        _status[key] = {"stale": True, "cached": False, "ts": None, "err": str(e)[:200]}
        return None


def _df_to_json(df):
    df = df.copy()
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            df[col] = df[col].dt.strftime("%Y-%m-%d")
        elif df[col].dtype == object:
            df[col] = df[col].map(lambda x: x.strftime("%Y-%m-%d") if isinstance(x, (dt.date, dt.datetime, pd.Timestamp)) else x)
    return json.loads(df.to_json(orient="records", force_ascii=False))


def _json_to_df(data):
    df = pd.DataFrame(data)
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"])
    return df


# ---------------- 行情 ----------------
def sina_index_cn(symbol):
    """A股指数：ak.index_zh_daily_sina"""
    import akshare as ak
    def fn():
        d = ak.index_zh_daily_sina(symbol=symbol)
        return _df_to_json(d[["date", "open", "high", "low", "close"]].dropna())
    d = cached("cn_" + symbol, fn)
    return _json_to_df(d) if d else None


def sina_index_hk(symbol):
    import akshare as ak
    def fn():
        d = ak.index_hk_daily_sina(symbol=symbol)
        d = d[["date", "open", "high", "low", "close", "amount"]].dropna(subset=["close"])
        return _df_to_json(d)
    d = cached("hk_" + symbol, fn)
    return _json_to_df(d) if d else None


def sina_index_us(symbol):
    import akshare as ak
    def fn():
        d = ak.index_us_daily_sina(symbol=symbol)
        d = d[["date", "open", "high", "low", "close"]].dropna()
        return _df_to_json(d)
    d = cached("us_" + symbol.replace(".", ""), fn)
    return _json_to_df(d) if d else None


def sina_us_etf(symbol):
    import akshare as ak
    def fn():
        d = ak.stock_us_hist_sina(symbol=symbol)
        d = d[["date", "open", "high", "low", "close"]].dropna()
        return _df_to_json(d)
    d = cached("usetf_" + symbol, fn)
    return _json_to_df(d) if d else None


# ---------------- 利率 / 汇率 / 流动性 ----------------
def fred(series, cosd="2024-01-01"):
    def fn():
        r = requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd={cosd}", timeout=40)
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text))
        df.columns = ["date", "value"]
        df["date"] = pd.to_datetime(df["date"])
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        df = df.dropna()
        return _df_to_json(df)
    d = cached("fred_" + series, fn)
    return _json_to_df(d) if d else None


def cboe(symbol):
    def fn():
        r = requests.get(f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{symbol}_History.csv", timeout=40, headers=UA)
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text))
        df.columns = [c.lower() for c in df.columns]
        df["date"] = pd.to_datetime(df["date"])
        return _df_to_json(df[["date", "close"]].dropna())
    d = cached("cboe_" + symbol, fn)
    return _json_to_df(d) if d else None


def hkma():
    def fn():
        r = requests.get("https://api.hkma.gov.hk/public/market-data-and-statistics/daily-monetary-statistics/daily-figures-interbank-liquidity?pagesize=10&sortby=end_of_date&sortorder=desc", timeout=40)
        return r.json()["result"]["records"]
    return cached("hkma", fn)


def usdcny():
    import akshare as ak
    def fn():
        d = ak.fx_spot_quote()
        row = d[d["货币对"] == "USD/CNY"].iloc[0]
        return {"mid": round(float((row["买报价"] + row["卖报价"]) / 2), 4)}
    return cached("usdcny", fn)


def usdhkd():
    d = fred("DEXHKUS", cosd="2023-01-01")
    return d


# ---------------- 中国宏观 ----------------
def cn_pmi():
    import akshare as ak
    def fn():
        d = ak.macro_china_pmi_manufacturing_cx()
        d.columns = ["date", "value", "chg"]
        d["date"] = pd.to_datetime(d["date"])
        return _df_to_json(d.dropna(subset=["value"]))
    d = cached("cn_pmi", fn)
    return _json_to_df(d) if d else None


def cn_money():
    import akshare as ak
    def fn():
        d = ak.macro_china_money_supply_sina()
        d = d[["统计时间", "货币(狭义货币M1)同比增长", "货币和准货币（广义货币M2）同比增长"]].copy()
        d.columns = ["month", "m1", "m2"]
        d["month"] = pd.to_datetime(d["month"].astype(str).str.replace(".", "-", regex=False) + "-01")
        return _df_to_json(d.sort_values("month"))
    d = cached("cn_money", fn)
    return _json_to_df(d) if d else None


def cn_social_fin():
    import akshare as ak
    def fn():
        d = ak.macro_china_social_financing()
        d = d[["月份", "社会融资规模增量"]].copy()
        d.columns = ["month", "amount"]
        d["month"] = pd.to_datetime(d["month"].astype(str) + "01")
        d["amount"] = pd.to_numeric(d["amount"], errors="coerce")
        return _df_to_json(d.dropna().sort_values("month"))
    d = cached("cn_social_fin", fn)
    return _json_to_df(d) if d else None


def cn_bond_yield():
    import akshare as ak
    def fn():
        d = ak.bond_china_yield(start_date=(dt.date.today() - dt.timedelta(days=20)).strftime("%Y%m%d"), end_date=dt.date.today().strftime("%Y%m%d"))
        d = d[d["曲线名称"] == "中债国债收益率曲线"][["日期", "10年", "3年"]].copy()
        d.columns = ["date", "cn10y", "cn3y"]
        d["date"] = pd.to_datetime(d["date"])
        return _df_to_json(d.sort_values("date"))
    d = cached("cn_bond", fn)
    return _json_to_df(d) if d else None


def cn_pe():
    import akshare as ak
    def fn():
        d = ak.stock_index_pe_lg(symbol="沪深300")
        d.columns = ["date", "index", "pe_eq_static", "pe_static", "pe_median_static", "pe_eq_ttm", "pe_ttm", "pe_median_ttm"]
        d["date"] = pd.to_datetime(d["date"])
        return _df_to_json(d.sort_values("date"))
    d = cached("cn_pe", fn)
    return _json_to_df(d) if d else None


def cn_dividend():
    import akshare as ak
    def fn():
        d = ak.stock_a_gxl_lg(symbol="上证A股")
        d.columns = ["date", "yield"]
        d["date"] = pd.to_datetime(d["date"])
        return _df_to_json(d.sort_values("date"))
    d = cached("cn_div", fn)
    return _json_to_df(d) if d else None


def cn_margin():
    import akshare as ak
    def fn():
        end = dt.date.today()
        d = ak.stock_margin_sse(start_date=(end - dt.timedelta(days=40)).strftime("%Y%m%d"), end_date=end.strftime("%Y%m%d"))
        d = d[["信用交易日期", "融资余额", "融资融券余额"]].copy()
        d.columns = ["date", "rz", "rzrq"]
        d["date"] = pd.to_datetime(d["date"])
        return _df_to_json(d.sort_values("date"))
    d = cached("cn_margin", fn)
    return _json_to_df(d) if d else None


def cn_turnover():
    """沪深两市股票成交额（亿元）"""
    import akshare as ak
    def fn():
        out = []
        for i in range(45):
            day = (dt.date.today() - dt.timedelta(days=i))
            ds = day.strftime("%Y%m%d")
            try:
                sse = ak.stock_deal_daily_sse(date=ds)
                sse_amt = float(sse.loc[sse["单日情况"] == "成交金额", "股票"].iloc[0])
                szse = ak.stock_summary_szse(date=ds)
                sz_amt = float(szse.loc[szse["证券类别"] == "股票", "成交金额"].iloc[0]) / 1e8
                out.append({"date": day.strftime("%Y-%m-%d"), "amount": sse_amt + sz_amt})
            except Exception:
                continue
        return sorted(out, key=lambda x: x["date"])
    d = cached("cn_turnover", fn)
    return _json_to_df(d) if d else None


def southbound():
    """南向资金净买入（亿元）。优先历史序列；失败用当日汇总并累积到本地历史文件。"""
    import akshare as ak
    def fn():
        errs = []
        try:
            d = ak.stock_hsgt_hist_em(symbol="南向资金")
            d = d[["日期", "当日成交净买额"]].copy()
            d.columns = ["date", "net"]
            d["date"] = pd.to_datetime(d["date"])
            return _df_to_json(d.sort_values("date"))
        except Exception as e:
            errs.append(str(e)[:120])
        try:
            d = ak.stock_hsgt_fund_flow_summary_em()
            d = d[(d["资金方向"] == "南向") & (d["类型"].str.contains("港股通"))]
            day = str(d["交易日"].iloc[0])
            net = float(d["成交净买额"].sum())
            p = os.path.join(CACHE, "hk_south_accum.json")
            hist = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
            hist[day] = round(net, 2)
            json.dump(hist, open(p, "w", encoding="utf-8"), ensure_ascii=False)
            return [{"date": k, "net": v} for k, v in sorted(hist.items())]
        except Exception as e:
            errs.append(str(e)[:120])
        raise RuntimeError(" | ".join(errs))
    d = cached("hk_south", fn)
    return _json_to_df(d) if d else None
