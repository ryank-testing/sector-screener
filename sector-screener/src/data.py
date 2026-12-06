"""數據層：股票池、行業分類、日線價格。

全部數據源集中喺呢個檔。之後想換收費數據源（Polygon、FMP 等），淨係改呢個檔就得。
"""
import io
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from .industries import classify

UA = {"User-Agent": "Mozilla/5.0 (sector-screener; personal use)"}
WIKI = {
    "sp500": "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
    "sp400": "https://en.wikipedia.org/wiki/List_of_S%26P_400_companies",
    "sp600": "https://en.wikipedia.org/wiki/List_of_S%26P_600_companies",
}
NASDAQ_LISTED = "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt"
OTHER_LISTED = "https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt"
EXCHANGE_CODES = {"N": "NYSE", "A": "AMEX", "P": "AMEX", "Z": "CBOE", "V": "IEX"}  # TradingView 前綴
JUNK_WORDS = ("warrant", "unit", " right", "preferred", "depositary", "notes due", "% ")


def _get(url):
    r = requests.get(url, headers=UA, timeout=30)
    r.raise_for_status()
    return r.text


def _sp_constituents():
    rows = []
    for idx, url in WIKI.items():
        tables = pd.read_html(io.StringIO(_get(url)))
        for t in tables:
            cols = {c: str(c).lower() for c in t.columns}
            sym = next((c for c, l in cols.items() if "symbol" in l or "ticker" in l), None)
            sub = next((c for c, l in cols.items() if "sub-industry" in l), None)
            sec = next((c for c, l in cols.items() if l.startswith("gics sector")), None)
            if sym is not None and sub is not None:
                for _, r in t.iterrows():
                    rows.append({"symbol": str(r[sym]).strip(), "index": idx,
                                 "gics_sector": str(r[sec]) if sec is not None else "",
                                 "label": str(r[sub])})
                break
    return pd.DataFrame(rows).drop_duplicates("symbol")


def _listing_files():
    """回傳 (Nasdaq 上市股票 set, 交易所對照 dict)。"""
    nas = pd.read_csv(io.StringIO(_get(NASDAQ_LISTED)), sep="|")
    nas = nas[(nas["Test Issue"] == "N") & (nas["ETF"] == "N")]
    nas = nas[~nas["Security Name"].str.lower().str.contains("|".join(JUNK_WORDS), regex=True, na=False)]
    nas = nas[nas["Symbol"].str.fullmatch(r"[A-Z]{1,5}", na=False)]
    exch = {s: "NASDAQ" for s in nas["Symbol"]}
    try:
        oth = pd.read_csv(io.StringIO(_get(OTHER_LISTED)), sep="|")
        for s, e in zip(oth["ACT Symbol"], oth["Exchange"]):
            exch.setdefault(str(s).replace("-", "."), EXCHANGE_CODES.get(e, ""))
    except Exception as e:  # noqa: BLE001
        print("otherlisted 讀取失敗（只影響 TradingView 交易所前綴）:", e)
    return set(nas["Symbol"]), exch


def yahoo_symbol(sym):
    return sym.replace(".", "-")


def build_universe(cache_dir: Path, refresh_days=30):
    """股票池 = S&P 1500 + 全部 Nasdaq 上市股票。每月刷新一次，其餘時間用快取。"""
    cache = cache_dir / "universe.csv"
    if cache.exists():
        age = (time.time() - cache.stat().st_mtime) / 86400
        if age < refresh_days:
            return pd.read_csv(cache, keep_default_na=False)
    sp = _sp_constituents()
    nasdaq, exch = _listing_files()
    extra = sorted(nasdaq - set(sp["symbol"]))
    nas_df = pd.DataFrame({"symbol": extra, "index": "nasdaq", "gics_sector": "", "label": ""})
    uni = pd.concat([sp, nas_df], ignore_index=True)
    uni["exchange"] = uni["symbol"].map(exch).fillna("")
    uni["industry"] = uni["label"].map(lambda x: classify(x) or "")
    cache_dir.mkdir(parents=True, exist_ok=True)
    uni.to_csv(cache, index=False)
    return uni


def fill_missing_industries(uni: pd.DataFrame, symbols, cache_dir: Path, max_lookups=1500):
    """Nasdaq 非 S&P 股票冇 GICS，用 Yahoo 嘅行業欄補。結果長期快取，唔使日日查。"""
    cache_file = cache_dir / "yahoo_industry.json"
    cache = json.loads(cache_file.read_text()) if cache_file.exists() else {}
    import yfinance as yf
    todo = [s for s in symbols if s not in cache][:max_lookups]
    for i, s in enumerate(todo):
        try:
            info = yf.Ticker(yahoo_symbol(s)).info
            cache[s] = info.get("industry") or info.get("sector") or ""
        except Exception:  # noqa: BLE001
            cache[s] = ""
        if i % 50 == 49:
            cache_file.write_text(json.dumps(cache))
            time.sleep(1)
    cache_file.write_text(json.dumps(cache))
    uni = uni.copy()
    miss = uni["industry"] == ""
    uni.loc[miss, "label"] = uni.loc[miss, "symbol"].map(cache).fillna("")
    uni.loc[miss, "industry"] = uni.loc[miss, "label"].map(lambda x: classify(x) or "")
    return uni


def download_prices(symbols, days):
    """回傳 dict：close / high / low / volume，每個係 DataFrame（index 日期，columns 代號）。"""
    import yfinance as yf
    period = f"{int(days * 1.5) + 30}d"
    frames = []
    ysyms = [yahoo_symbol(s) for s in symbols]
    back = {yahoo_symbol(s): s for s in symbols}
    for i in range(0, len(ysyms), 400):
        chunk = ysyms[i:i + 400]
        for attempt in range(3):
            try:
                df = yf.download(chunk, period=period, interval="1d", auto_adjust=True,
                                 group_by="column", progress=False, threads=True)
                frames.append(df)
                break
            except Exception as e:  # noqa: BLE001
                print(f"下載失敗（第 {attempt + 1} 次）:", e)
                time.sleep(5)
    if not frames:
        raise RuntimeError("價格下載全部失敗")
    out = {}
    for field, key in [("Close", "close"), ("High", "high"), ("Low", "low"), ("Volume", "volume")]:
        parts = [f[field] for f in frames if field in f.columns.get_level_values(0)]
        df = pd.concat(parts, axis=1)
        df = df.loc[:, ~df.columns.duplicated()].rename(columns=back)
        out[key] = df.sort_index().tail(days)
    return out


def now_utc():
    return datetime.now(timezone.utc).isoformat(timespec="minutes")
