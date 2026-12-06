"""宏觀背景欄：免費數據（Yahoo Finance + 美聯儲 FRED），用固定規則判斷，唔使 AI。

每個指標輸出：數值、變化、狀態（good / bad / watch / neutral）同中英文一句解釋。
規則只係歷史上多數情況，唔係定律；亦唔會影響板塊評分。
"""
import io

import pandas as pd
import requests

FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"
UA = {"User-Agent": "Mozilla/5.0 (sector-screener; personal use)"}


def _fred(series_id):
    r = requests.get(FRED.format(series_id), headers=UA, timeout=30)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = ["date", "v"]
    df["v"] = pd.to_numeric(df["v"], errors="coerce")
    return df.dropna().set_index(pd.to_datetime(df.dropna()["date"]))["v"]


def _yahoo(symbol):
    import yfinance as yf
    df = yf.download(symbol, period="9mo", interval="1d", auto_adjust=False, progress=False)
    s = df["Close"]
    if isinstance(s, pd.DataFrame):
        s = s.iloc[:, 0]
    return s.dropna()


def _chg(s, n):
    return float(s.iloc[-1] - s.iloc[-1 - n]) if len(s) > n else None


def _pchg(s, n):
    return float(s.iloc[-1] / s.iloc[-1 - n] - 1) if len(s) > n else None


def _item(key, value, unit, change, change_label, state, zh, en):
    return {"key": key, "value": None if value is None else round(float(value), 2), "unit": unit,
            "change": None if change is None else round(float(change), 4), "change_label": change_label,
            "state": state, "zh": zh, "en": en}


def evaluate(src):
    """src: dict 名 → pd.Series。回傳 dashboard 用嘅宏觀 dict。缺數據嘅指標會跳過。"""
    items = []

    s = src.get("us10y")
    if s is not None and len(s) > 25:
        c = _chg(s, 20)
        if c >= 0.25:
            st, zh, en = "bad", "10 年債息一個月急升，壓低估值，科技同增長股最受壓。", "10Y yield jumped over the month, pressuring valuations; tech and growth stocks feel it most."
        elif c <= -0.25:
            st, zh, en = "good", "10 年債息一個月明顯回落，通常利好科技、增長股同細價股。", "10Y yield fell notably over the month, usually supportive for tech, growth and small caps."
        else:
            st, zh, en = "neutral", "10 年債息一個月變化唔大，對估值影響有限。", "10Y yield little changed over the month; limited valuation impact."
        items.append(_item("us10y", s.iloc[-1], "%", c, "20D", st, zh, en))

    a, b = src.get("us10y"), src.get("us2y")
    if a is not None and b is not None and len(a) and len(b):
        spread = float(a.iloc[-1] - b.iloc[-1])
        if spread < 0:
            st, zh, en = "watch", "2 年同 10 年息差倒掛，市場擔心衰退。", "2s10s curve is inverted: the market is pricing recession risk."
        else:
            st, zh, en = "neutral", "息差正常（10 年高過 2 年）。", "Curve is normal (10Y above 2Y)."
        items.append(_item("curve", spread, "pp", None, "", st, zh, en))

    s = src.get("hy_spread")
    if s is not None and len(s) > 25:
        c = _chg(s, 20)
        if c >= 0.5 or s.iloc[-1] >= 5:
            st, zh, en = "bad", "高收益債息差擴闊，資金避險，好多時早過股市轉弱。", "High-yield spreads are widening: money is getting defensive, often ahead of stocks weakening."
        elif c <= -0.3:
            st, zh, en = "good", "高收益債息差收窄，風險胃納改善。", "High-yield spreads are tightening: risk appetite is improving."
        else:
            st, zh, en = "neutral", "信貸息差穩定，未見避險訊號。", "Credit spreads stable; no risk-off signal."
        items.append(_item("hy_spread", s.iloc[-1], "%", c, "20D", st, zh, en))

    s = src.get("dxy")
    if s is not None and len(s) > 25:
        c = _pchg(s, 20)
        if c >= 0.02:
            st, zh, en = "bad", "美元一個月急升，跨國企業盈利同原材料板塊受壓。", "Dollar rallied over the month, weighing on multinationals and materials."
        elif c <= -0.02:
            st, zh, en = "good", "美元一個月轉弱，利好跨國企業、原材料同新興市場。", "Dollar weakened over the month, helping multinationals, materials and emerging markets."
        else:
            st, zh, en = "neutral", "美元走勢平穩。", "Dollar steady."
        items.append(_item("dxy", s.iloc[-1], "", c, "20D %", st, zh, en))

    s = src.get("vix")
    if s is not None and len(s):
        v = float(s.iloc[-1])
        if v >= 30:
            st, zh, en = "watch", "VIX 高過 30，屬恐慌期，多數喺跌市後段出現。", "VIX above 30: panic territory, usually seen late in a selloff."
        elif v >= 20:
            st, zh, en = "bad", "VIX 喺 20 至 30，市場緊張，波動大。", "VIX between 20 and 30: market is tense and volatile."
        else:
            st, zh, en = "good", "VIX 低過 20，市場情緒平靜。", "VIX below 20: market mood is calm."
        items.append(_item("vix", v, "", _chg(s, 20), "20D", st, zh, en))

    s = src.get("oil")
    if s is not None and len(s) > 25:
        c = _pchg(s, 20)
        if c >= 0.10:
            st, zh, en = "watch", "油價一個月升超過 10%，能源板塊受惠，但通脹壓力增加。", "Oil up over 10% in a month: good for energy, but adds inflation pressure."
        elif c <= -0.10:
            st, zh, en = "watch", "油價一個月跌超過 10%，能源板塊受壓，通脹壓力減輕。", "Oil down over 10% in a month: energy under pressure, inflation pressure eases."
        else:
            st, zh, en = "neutral", "油價變化溫和。", "Oil moves are moderate."
        items.append(_item("oil", s.iloc[-1], "$", c, "20D %", st, zh, en))

    s = src.get("fed_funds")
    if s is not None and len(s) > 70:
        c = _chg(s, 63)
        if c <= -0.2:
            st, zh, en = "good", "聯儲局近 3 個月減緊息，通常利好增長股同細價股。", "Fed has been cutting over the past 3 months, usually supportive for growth and small caps."
        elif c >= 0.2:
            st, zh, en = "bad", "聯儲局近 3 個月加緊息，資金成本上升。", "Fed has been hiking over the past 3 months; funding costs are rising."
        else:
            st, zh, en = "neutral", "聯儲局利率近 3 個月冇變。", "Fed rate unchanged over the past 3 months."
        items.append(_item("fed_funds", s.iloc[-1], "%", c, "3M", st, zh, en))

    s = src.get("cpi")
    if s is not None and len(s) > 16:
        yoy = s.pct_change(12) * 100
        c = round(float(yoy.iloc[-1] - yoy.iloc[-4]), 2)
        if c >= 0.3:
            st, zh, en = "bad", "通脹近 3 個月回升，減息機會變細，增長股受壓。", "Inflation has picked up over 3 months, lowering odds of cuts; growth stocks feel it."
        elif c <= -0.3:
            st, zh, en = "good", "通脹近 3 個月回落，有利減息預期。", "Inflation has eased over 3 months, supporting rate-cut hopes."
        else:
            st, zh, en = "neutral", "通脹大致持平。", "Inflation roughly flat."
        items.append(_item("cpi", yoy.iloc[-1], "%", c, "3M", st, zh, en))

    s = src.get("unemployment")
    if s is not None and len(s) > 13:
        c = round(float(s.iloc[-3:].mean() - s.iloc[-15:-3].min()), 2)
        if c >= 0.5:
            st, zh, en = "bad", "失業率明顯上升，衰退風險增加。", "Unemployment is rising noticeably: recession risk is up."
        elif c >= 0.3:
            st, zh, en = "watch", "失業率開始上升，要留意。", "Unemployment is starting to rise; worth watching."
        else:
            st, zh, en = "neutral", "就業市場穩定。", "Job market stable."
        items.append(_item("unemployment", s.iloc[-1], "%", c, "vs 12M low", st, zh, en))

    good = sum(i["state"] == "good" for i in items)
    bad = sum(i["state"] == "bad" for i in items)
    if bad >= good + 2:
        tone, zh, en = "bad", "宏觀環境偏淡：不利因素明顯多過有利因素，強勢板塊要特別睇佢守唔守得住。", "Macro backdrop leans negative: headwinds clearly outnumber tailwinds, so check whether leading sectors can hold."
    elif good >= bad + 2:
        tone, zh, en = "good", "宏觀環境偏好：有利因素多過不利因素，對進攻型板塊較有利。", "Macro backdrop leans positive: tailwinds outnumber headwinds, which favours offensive sectors."
    else:
        tone, zh, en = "neutral", "宏觀環境中性：有利同不利因素差唔多，板塊走勢主要睇資金輪動。", "Macro backdrop is mixed: tailwinds and headwinds roughly balance, so sector moves come down to rotation."
    rates_up = any(i["key"] == "us10y" and i["state"] == "bad" for i in items)
    return {"items": items, "tone": tone, "summary_zh": zh, "summary_en": en, "rates_up": rates_up}


def fetch():
    """真數據。每個來源獨立 try，一個壞咗唔影響其他。"""
    src = {}
    for key, sym in [("us10y", "^TNX"), ("dxy", "DX-Y.NYB"), ("vix", "^VIX"), ("oil", "CL=F")]:
        try:
            src[key] = _yahoo(sym)
        except Exception as e:  # noqa: BLE001
            print("宏觀數據失敗", key, e)
    for key, sid in [("us2y", "DGS2"), ("hy_spread", "BAMLH0A0HYM2"), ("fed_funds", "DFF"),
                     ("cpi", "CPIAUCSL"), ("unemployment", "UNRATE")]:
        try:
            src[key] = _fred(sid)
        except Exception as e:  # noqa: BLE001
            print("宏觀數據失敗", key, e)
    if "us10y" not in src:
        try:
            src["us10y"] = _fred("DGS10")
        except Exception:  # noqa: BLE001
            pass
    return evaluate(src)


def demo():
    """示範：虛構數字。"""
    import numpy as np
    idx = pd.bdate_range(end="2026-12-04", periods=200)
    mon = pd.date_range(end="2026-11-01", periods=30, freq="MS")
    r = np.random.default_rng(3)
    src = {
        "us10y": pd.Series(np.linspace(4.1, 4.45, 200) + r.normal(0, .02, 200), idx),
        "us2y": pd.Series(np.linspace(3.9, 4.05, 200), idx),
        "hy_spread": pd.Series(np.linspace(3.2, 3.9, 200), idx),
        "dxy": pd.Series(np.linspace(100, 103.5, 200), idx),
        "vix": pd.Series(np.linspace(15, 24, 200), idx),
        "oil": pd.Series(np.linspace(72, 70, 200), idx),
        "fed_funds": pd.Series(np.r_[np.full(120, 4.33), np.full(80, 4.08)], idx),
        "cpi": pd.Series(300 * np.cumprod(np.full(30, 1.0024)), mon),
        "unemployment": pd.Series(np.r_[np.full(26, 4.1), [4.2, 4.3, 4.4, 4.5]], mon),
    }
    return evaluate(src)
