# -*- coding: utf-8 -*-
"""数据抓取层：带本地缓存与失败回退。
所有抓取函数返回 pandas.DataFrame / dict，失败时回退到 cache 中最近一次成功结果并标记 stale。
"""
import os, json, time, io, datetime as dt
import pandas as pd
import requests

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, "cache")
SEED_FILE = os.path.join(BASE, "data", "aux_seed.json")
os.makedirs(CACHE, exist_ok=True)
TTL = int(os.environ.get("CACHE_TTL_HOURS", "4")) * 3600

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
_status = {}
_dj_memo = None


def _read_seed(key):
    if not os.path.exists(SEED_FILE):
        return None
    try:
        with open(SEED_FILE, "r", encoding="utf-8") as f:
            return json.load(f).get(key)
    except Exception:
        return None


def save_seed(keys):
    """把关键低体量序列写入 data/aux_seed.json，供云端无状态节点异常时兜底（仍标红 stale）。"""
    os.makedirs(os.path.dirname(SEED_FILE), exist_ok=True)
    seed = {}
    if os.path.exists(SEED_FILE):
        try:
            seed = json.load(open(SEED_FILE, "r", encoding="utf-8"))
        except Exception:
            seed = {}
    for k in keys:
        c = _read_cache(k)
        if c and "data" in c:
            seed[k] = {"ts": c.get("ts"), "data": c["data"]}
    with open(SEED_FILE, "w", encoding="utf-8") as f:
        json.dump(seed, f, ensure_ascii=False)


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
        sd = _read_seed(key)
        if sd:
            _status[key] = {"stale": True, "cached": True, "ts": sd.get("ts"), "err": str(e)[:200]}
            return sd["data"]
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
        last_err = None
        for _ in range(3):
            try:
                r = requests.get(f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{symbol}_History.csv", timeout=40, headers=UA)
                r.raise_for_status()
                df = pd.read_csv(io.StringIO(r.text))
                df.columns = [c.lower() for c in df.columns]
                df["date"] = pd.to_datetime(df["date"])
                return _df_to_json(df[["date", "close"]].dropna())
            except Exception as e:
                last_err = e
                time.sleep(1.5)
        raise last_err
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


# ---------------- 新增免费公开源（补齐原未接入项） ----------------
def cn_pmi_nbs():
    """国家统计局官方制造业/非制造业 PMI（东方财富数据中心同步）"""
    def fn():
        url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
        params = {
            "columns": "REPORT_DATE,TIME,MAKE_INDEX,MAKE_SAME,NMAKE_INDEX,NMAKE_SAME",
            "pageNumber": "1",
            "pageSize": "60",
            "sortColumns": "REPORT_DATE",
            "sortTypes": "-1",
            "source": "WEB",
            "client": "WEB",
            "reportName": "RPT_ECONOMY_PMI",
        }
        r = requests.get(url, params=params, headers=UA, timeout=30)
        r.raise_for_status()
        rows = r.json()["result"]["data"]
        out = []
        for x in rows:
            if x.get("MAKE_INDEX") is None:
                continue
            dstr = str(x["REPORT_DATE"])[:10]
            out.append({
                "date": dstr,
                "value": float(x["MAKE_INDEX"]),
                "nmake": float(x["NMAKE_INDEX"]) if x.get("NMAKE_INDEX") is not None else None,
            })
        if not out:
            raise RuntimeError("empty NBS PMI")
        return sorted(out, key=lambda r: r["date"])
    d = cached("cn_pmi_nbs", fn)
    return _json_to_df(d) if d else None


def index_valuation(code):
    """蛋卷基金全球指数估值（code: HKHSI / SP500 等）：PE-TTM、PB、十年分位、股息率与5年PE历史"""
    global _dj_memo
    def fn():
        global _dj_memo
        if _dj_memo is None:
            r = requests.get("https://danjuanfunds.com/djapi/index_eva/dj", headers=UA, timeout=25)
            r.raise_for_status()
            _dj_memo = {it["index_code"]: it for it in r.json()["data"]["items"]}
        if code not in _dj_memo:
            raise RuntimeError(f"index {code} not in danjuan")
        it = _dj_memo[code]
        rh = requests.get(f"https://danjuanfunds.com/djapi/index_eva/pe_history/{code}?day=5y", headers=UA, timeout=25)
        rh.raise_for_status()
        hist = rh.json().get("data", {}).get("index_eva_pe_growths", [])
        pe_now = float(it["pe"])
        pe_chg4w = round(pe_now - float(hist[-5]["pe"]), 2) if len(hist) >= 5 else None
        dt_str = dt.datetime.fromtimestamp(it["ts"] / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
        return {
            "code": code,
            "name": it.get("name", code),
            "date": dt_str,
            "pe": round(pe_now, 2),
            "ey": round(100.0 / pe_now, 2) if pe_now > 0 else None,
            "pb": round(float(it.get("pb") or 0), 2),
            "pe_pct": round(float(it.get("pe_percentile") or 0) * 100, 1),
            "div_yield": round(float(it.get("yeild") or 0) * 100, 2),
            "pe_chg4w": pe_chg4w,
        }
    return cached("val_" + code, fn)


def hkex_short_selling():
    """香港交易所官方主板每日日报（d{YYMMDD}e.htm 尾部汇总）：卖空成交额与占总成交比例"""
    import re
    def fn():
        out = []
        today = dt.date.today()
        for i in range(18):
            day = today - dt.timedelta(days=i)
            if day.weekday() >= 5:
                continue
            ds = day.strftime("%y%m%d")
            url = f"https://www.hkex.com.hk/eng/stat/smstat/dayquot/d{ds}e.htm"
            try:
                r = requests.get(url, headers={**UA, "Range": "bytes=-550000"}, timeout=20)
                if r.status_code not in (200, 206) or len(r.text) < 2000:
                    continue
                t = r.text
                ia = t.find("(A) Short Selling of Designated Securities")
                ic = t.find("(C) Short Selling of all Designated Securities")
                if ic == -1:
                    continue
                sec_a = t[ia:ic] if ia != -1 else ""
                sec_c = t[ic:ic + 1800]
                m_ss = re.search(r"Short Selling Turnover Total Value \(\$\)\s*:\s*HKD\s*([\d,]+)", sec_c)
                m_tot = re.search(r"Total market turnover\s*:\s*HKD\s*([\d,]+)", sec_c)
                m_ex = re.search(r"Short Selling Turnover Total Value \(\$\)\s*:\s*HKD\s*([\d,]+)", sec_a)
                if not (m_ss and m_tot):
                    continue
                ss_hkd = int(m_ss.group(1).replace(",", ""))
                tot_hkd = int(m_tot.group(1).replace(",", ""))
                ex_hkd = int(m_ex.group(1).replace(",", "")) if m_ex else ss_hkd
                if tot_hkd <= 0:
                    continue
                out.append({
                    "date": day.strftime("%Y-%m-%d"),
                    "ss_hkd": ss_hkd,
                    "tot_hkd": tot_hkd,
                    "ratio": round(ss_hkd / tot_hkd * 100, 2),
                    "ratio_ex_etp": round(ex_hkd / tot_hkd * 100, 2),
                })
                if len(out) >= 6:
                    break
            except Exception:
                continue
        if not out:
            raise RuntimeError("no HKEX dayquot short selling parsed")
        return sorted(out, key=lambda x: x["date"])
    d = cached("hk_short", fn)
    return _json_to_df(d) if d else None


def cboe_putcall():
    """CBOE 官方每日市场期权统计 JSON：Total / Equity / Index Put-Call Ratio"""
    def fn():
        out = []
        today = dt.date.today()
        for i in range(18):
            day = today - dt.timedelta(days=i)
            if day.weekday() >= 5:
                continue
            ds = day.isoformat()
            url = f"https://cdn.cboe.com/data/us/options/market_statistics/daily/{ds}_daily_options"
            try:
                r = requests.get(url, headers=UA, timeout=15)
                if r.status_code != 200:
                    continue
                rmap = {x["name"]: float(x["value"]) for x in r.json().get("ratios", []) if x.get("value") is not None}
                if "TOTAL PUT/CALL RATIO" not in rmap:
                    continue
                out.append({
                    "date": ds,
                    "total": rmap.get("TOTAL PUT/CALL RATIO"),
                    "equity": rmap.get("EQUITY PUT/CALL RATIO"),
                    "index": rmap.get("INDEX PUT/CALL RATIO"),
                    "spx": rmap.get("SPX + SPXW + SPXO PUT/CALL RATIO"),
                })
                if len(out) >= 6:
                    break
            except Exception:
                continue
        if not out:
            raise RuntimeError("no CBOE daily_options available")
        return sorted(out, key=lambda x: x["date"])
    d = cached("cboe_pc", fn)
    return _json_to_df(d) if d else None


def cftc_sp500():
    """美国 CFTC 官方金融期货 COT 周报：E-mini S&P 500（代码 13874A）资管机构与杠杆基金净仓位"""
    import zipfile, csv
    def fn():
        by_date = {}
        yr = dt.date.today().year
        for y in (yr - 1, yr):
            try:
                r = requests.get(f"https://www.cftc.gov/files/dea/history/fut_fin_txt_{y}.zip", headers=UA, timeout=35)
                if r.status_code != 200:
                    continue
                zf = zipfile.ZipFile(io.BytesIO(r.content))
                df = pd.read_csv(zf.open(zf.namelist()[0]), low_memory=False)
                sp = df[df["CFTC_Contract_Market_Code"].astype(str).str.strip() == "13874A"]
                for _, row in sp.iterrows():
                    oi = float(row["Open_Interest_All"])
                    if oi <= 0:
                        continue
                    dstr = str(row["Report_Date_as_YYYY-MM-DD"]).strip()
                    am_net = (float(row["Asset_Mgr_Positions_Long_All"]) - float(row["Asset_Mgr_Positions_Short_All"])) / oi * 100
                    lev_net = (float(row["Lev_Money_Positions_Long_All"]) - float(row["Lev_Money_Positions_Short_All"])) / oi * 100
                    by_date[dstr] = {"date": dstr, "oi": int(oi), "am_net": round(am_net, 2), "lev_net": round(lev_net, 2)}
            except Exception:
                continue
        try:
            rw = requests.get("https://www.cftc.gov/dea/newcot/FinFutWk.txt", headers=UA, timeout=25)
            if rw.status_code == 200:
                for row in csv.reader(io.StringIO(rw.text)):
                    if len(row) > 16 and row[3].strip() == "13874A":
                        oi = float(row[7].strip())
                        if oi > 0:
                            dstr = row[2].strip()
                            am_net = (float(row[11].strip()) - float(row[12].strip())) / oi * 100
                            lev_net = (float(row[14].strip()) - float(row[15].strip())) / oi * 100
                            by_date[dstr] = {"date": dstr, "oi": int(oi), "am_net": round(am_net, 2), "lev_net": round(lev_net, 2)}
        except Exception:
            pass
        if not by_date:
            raise RuntimeError("empty CFTC COT 13874A")
        return [by_date[k] for k in sorted(by_date.keys())[-30:]]
    d = cached("cftc_sp500", fn)
    return _json_to_df(d) if d else None


def cn_breadth():
    """A股全市场涨跌家数与涨跌停统计：财联社情绪接口为主，东方财富轻量指数概览+涨停池为备"""
    def fn():
        errs = []
        try:
            u1 = "https://x-quote.cls.cn/v2/quote/a/stock/emotion?app=CailianpressWeb&os=web&sv=7.7.5"
            r1 = requests.get(u1, headers=UA, timeout=15).json()
            d1 = r1.get("data") or {}
            dis = d1.get("up_down_dis") or {}
            if dis.get("rise_num") is not None and d1.get("up_ratio_num") is not None:
                u_dt = "https://x-quote.cls.cn/quote/stock/emotion_options?app=CailianpressWeb&os=web&sv=7.7.5"
                dt_str = dt.date.today().isoformat()
                try:
                    dt_str = requests.get(u_dt, headers=UA, timeout=10).json().get("data", {}).get("date") or dt_str
                except Exception:
                    pass
                return {
                    "date": dt_str,
                    "rise": int(dis["rise_num"]),
                    "fall": int(dis["fall_num"]),
                    "flat": int(dis.get("flat_num") or 0),
                    "zt": int(d1["up_ratio_num"]),
                    "zt_all": int(dis.get("up_num") or d1["up_ratio_num"]),
                    "dt": int(dis.get("down_num") or 0),
                    "zb": int(d1.get("up_open_num") or 0),
                    "degree": int(float(d1.get("market_degree") or 50)),
                    "src": "财联社行情情绪接口",
                }
        except Exception as e:
            errs.append("cls:" + str(e)[:80])
        try:
            u2 = "https://push2.eastmoney.com/api/qt/ulist.np/get?fltt=2&secids=1.000001,0.399001,0.899050&fields=f12,f14,f104,f105,f106"
            diff = requests.get(u2, headers=UA, timeout=15).json()["data"]["diff"]
            rise = sum(int(x.get("f104") or 0) for x in diff)
            fall = sum(int(x.get("f105") or 0) for x in diff)
            flat = sum(int(x.get("f106") or 0) for x in diff)
            import akshare as ak
            zt_n = dt_n = zb_n = 0
            day_str = dt.date.today().isoformat()
            for k in range(10):
                d_try = (dt.date.today() - dt.timedelta(days=k))
                if d_try.weekday() >= 5:
                    continue
                ds = d_try.strftime("%Y%m%d")
                try:
                    zdf = ak.stock_zt_pool_em(date=ds)
                    if zdf is not None and len(zdf) > 0:
                        zt_n = int(len(zdf))
                        day_str = d_try.isoformat()
                        try:
                            ddf = ak.stock_zt_pool_dtgc_em(date=ds)
                            dt_n = int(len(ddf)) if ddf is not None else 0
                        except Exception:
                            dt_n = 0
                        try:
                            zbdf = ak.stock_zt_pool_zbgc_em(date=ds)
                            zb_n = int(len(zbdf)) if zbdf is not None else 0
                        except Exception:
                            zb_n = 0
                        break
                except Exception:
                    continue
            if rise + fall > 0:
                return {
                    "date": day_str,
                    "rise": rise, "fall": fall, "flat": flat,
                    "zt": zt_n, "zt_all": zt_n, "dt": dt_n, "zb": zb_n,
                    "degree": round(rise / max(1, rise + fall) * 100),
                    "src": "东方财富轻量概览+涨停池",
                }
        except Exception as e:
            errs.append("em:" + str(e)[:80])
        raise RuntimeError(" | ".join(errs) or "cn_breadth failed")
    return cached("cn_breadth", fn)
