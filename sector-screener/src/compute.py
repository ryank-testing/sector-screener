"""指標同評分。全部用日線收市數據。"""
import numpy as np
import pandas as pd

from .industries import INFO, DEFENSIVE_GROUP, GROUP_ORDER


def _ret(s, n):
    return s.iloc[-1] / s.iloc[-1 - n] - 1


def regime(spy: pd.Series, cfg):
    rc, pc = cfg["regime"], cfg["prior_low"]
    last = spy.iloc[-1]
    hi = spy.iloc[-rc["swing_window"]:].max()
    dd = last / hi - 1
    ma_long = spy.iloc[-rc["ma_long"]:].mean()
    ma_short = spy.iloc[-rc["ma_short"]:].mean()
    prior_low = spy.iloc[-pc["window"]:-pc["exclude_recent"]].min()
    down = dd <= -rc["drawdown_pct"] / 100 or last < ma_long
    no_new_low_5d = spy.iloc[-5:].min() > spy.iloc[-rc["swing_window"]:-5].min()
    if down and last > ma_short and no_new_low_5d:
        state, label = "recover", "回穩"
    elif down:
        state, label = "down", "跌市"
    else:
        state, label = "up", "升市"
    return {
        "state": state, "label": label,
        "drawdown": round(float(dd), 4),
        "below_ma_long": bool(last < ma_long),
        "above_ma_short": bool(last > ma_short),
        "retest_low": bool(last <= prior_low * (1 + pc["retest_pct"] / 100)),
    }


def stock_metrics(px, bench, cfg):
    close, vol = px["close"], px["volume"]
    spy = close[bench]
    last = close.iloc[-1]
    r = close.pct_change(fill_method=None)
    out = pd.DataFrame(index=close.columns)
    out["price"] = last
    for n in cfg["lookbacks"] + [cfg["long_lookback"]]:
        out[f"rel_{n}"] = (last / close.iloc[-1 - n] - 1) - _ret(spy, n)

    sw = cfg["regime"]["swing_window"]
    hi_date = spy.iloc[-sw:].idxmax()
    out["downleg_rel"] = (last / close.loc[hi_date] - 1) - (spy.iloc[-1] / spy.loc[hi_date] - 1)

    w, ex = cfg["prior_low"]["window"], cfg["prior_low"]["exclude_recent"]
    out["holds_low"] = close.iloc[-ex:].min() >= close.iloc[-w:-ex].min()

    rn = cfg["rs"]["new_high_window"]
    rs = close.div(spy, axis=0)
    out["rs_new_high"] = rs.iloc[-1] >= rs.iloc[-rn:].max() * 0.999
    spy_at_high = spy.iloc[-1] >= spy.iloc[-rn:].max() * 0.999
    out["rs_lead"] = out["rs_new_high"] & (not spy_at_high)

    vw = cfg["volume"]["window"]
    v, rr = vol.iloc[-vw:], r.iloc[-vw:]
    out["vol_dry"] = v.where(rr < 0).mean() < v.where(rr > 0).mean()

    out["dist50"] = last / close.iloc[-50:].mean() - 1

    bw = cfg["beta"]["window"]
    rb = r.iloc[-bw:]
    m = rb[bench]
    cov = rb.sub(rb.mean()).mul(m - m.mean(), axis=0).sum() / (bw - 1)
    out["beta"] = cov / m.var()

    out["dollar_vol"] = (close * vol).iloc[-20:].mean()
    out["valid"] = close.iloc[-(cfg["long_lookback"] + 21):].notna().all()
    return out


def sector_frame(px, members: pd.DataFrame, stocks: pd.DataFrame, bench, cfg):
    """members: symbol + industry。回傳每個細分行業一行。"""
    close = px["close"]
    spy = close[bench]
    r = close[members["symbol"]].pct_change(fill_method=None).clip(-0.5, 0.5)
    rows, series = [], {}
    for ind, grp in members.groupby("industry"):
        syms = list(grp["symbol"])
        idx = (1 + r[syms].mean(axis=1, skipna=True).fillna(0)).cumprod()
        st = stocks.loc[syms]
        row = {"id": ind, "n": len(syms)}
        for n in cfg["lookbacks"] + [cfg["long_lookback"]]:
            row[f"rel_{n}"] = _ret(idx, n) - _ret(spy, n)
        row["breadth"] = float((st["rel_20"] > 0).mean())
        row["holds"] = float(st["holds_low"].mean())
        row["rs_high"] = float(st["rs_new_high"].mean())
        row["rs_high_n"] = int(st["rs_new_high"].sum())
        row["dv"] = float(st["dollar_vol"].sum())  # 成員 20 日平均成交額總和，熱力圖格仔大細用
        rows.append(row)
        series[ind] = idx  # 等權重板塊指數
    return pd.DataFrame(rows).set_index("id"), series


def score_sectors(sec: pd.DataFrame, cfg):
    w = cfg["score_weights"]
    pct = lambda s: s.rank(pct=True) * 100  # noqa: E731
    base = (w["breadth"] * pct(sec["breadth"]) + w["holds_low"] * pct(sec["holds"])
            + w["rs_high"] * pct(sec["rs_high"]) + w["rel_long"] * pct(sec[f"rel_{cfg['long_lookback']}"]))
    scores, ranks = {}, {}
    for n in cfg["lookbacks"]:
        s = (base + w["rel_selected"] * pct(sec[f"rel_{n}"])) / sum(w.values())
        scores[n] = s
        ranks[n] = s.rank(ascending=False, method="min").astype(int)
    return scores, ranks


def truncate(px, offset):
    return px if offset == 0 else {k: v.iloc[:-offset] for k, v in px.items()}


def run_all(px, uni: pd.DataFrame, cfg, bench):
    """主計算。回傳 dashboard 用嘅 dict（未加 meta）。"""
    uc = cfg["universe"]
    stocks = stock_metrics(px, bench, cfg)
    liquid = stocks[(stocks["valid"]) & (stocks["price"] >= uc["min_price"])
                    & (stocks["dollar_vol"] >= uc["min_dollar_volume"])].index
    members = uni[(uni["symbol"].isin(liquid)) & (uni["industry"] != "")][["symbol", "industry", "exchange"]]
    counts = members["industry"].value_counts()
    members = members[members["industry"].isin(counts[counts >= uc["min_members_per_industry"]].index)]

    sec, series = sector_frame(px, members, stocks, bench, cfg)
    scores, ranks = score_sectors(sec, cfg)

    past_ranks = {}
    for off in cfg["rank_change"]:
        pp = truncate(px, off)
        st_p = stock_metrics(pp, bench, cfg)
        sec_p, _ = sector_frame(pp, members, st_p, bench, cfg)
        _, past_ranks[off] = score_sectors(sec_p, cfg)

    chart_n = cfg["chart_days"]
    dates = [d.strftime("%Y-%m-%d") for d in px["close"].index[-chart_n:]]
    spy_c = px["close"][bench].iloc[-chart_n:]
    sectors_out = []
    for ind in sec.index:
        info = INFO[ind]
        ix = series[ind].iloc[-chart_n:]
        s = (ix / spy_c / (ix.iloc[0] / spy_c.iloc[0]) * 100).round(2)
        ixn = (ix / ix.iloc[0] * 100).round(2)
        sectors_out.append({
            "id": ind, "name": info["name"], "group": info["group"], "etf": info["etf"],
            "defensive": info["group"] == DEFENSIVE_GROUP, "n": int(sec.at[ind, "n"]),
            "score": {n: round(float(scores[n][ind]), 1) for n in cfg["lookbacks"]},
            "rank": {n: int(ranks[n][ind]) for n in cfg["lookbacks"]},
            "rank_chg": {off: {n: int(past_ranks[off][n].get(ind, ranks[n][ind]) - ranks[n][ind])
                               for n in cfg["lookbacks"]} for off in cfg["rank_change"]},
            "rel": {n: round(float(sec.at[ind, f"rel_{n}"]), 4)
                    for n in cfg["lookbacks"] + [cfg["long_lookback"]]},
            "breadth": round(sec.at[ind, "breadth"], 3), "holds": round(sec.at[ind, "holds"], 3),
            "rs_high": round(sec.at[ind, "rs_high"], 3), "rs_high_n": int(sec.at[ind, "rs_high_n"]), "dv": round(float(sec.at[ind, "dv"]) / 1e6, 1),
            "rs_series": [None if np.isnan(x) else float(x) for x in s.values],
            "idx_series": [None if np.isnan(x) else float(x) for x in ixn.values],
        })

    dl = cfg["beta"]["defensive_like"]
    st = stocks.loc[members["symbol"]]
    stocks_out = []
    for (_, m), (sym, row) in zip(members.iterrows(), st.iterrows()):
        f = lambda x, d=4: None if pd.isna(x) else round(float(x), d)  # noqa: E731
        stocks_out.append({
            "s": sym, "ex": m["exchange"], "ind": m["industry"], "p": f(row["price"], 2),
            "rel": {n: f(row[f"rel_{n}"]) for n in cfg["lookbacks"] + [cfg["long_lookback"]]},
            "dl": f(row["downleg_rel"]), "hl": bool(row["holds_low"]), "rh": bool(row["rs_new_high"]),
            "lead": bool(row["rs_lead"]), "vd": bool(row["vol_dry"]), "d50": f(row["dist50"]),
            "beta": f(row["beta"], 2),
            "dlike": bool(INFO[m["industry"]]["group"] != DEFENSIVE_GROUP and pd.notna(row["beta"])
                          and row["beta"] < dl),
        })

    close = px["close"]
    indices = []
    for sym in cfg["reference_indices"]:
        if sym in close:
            s = close[sym]
            indices.append({"s": sym, "p": round(float(s.iloc[-1]), 2),
                            "ret": {n: round(float(_ret(s, n)), 4) for n in cfg["lookbacks"]},
                            "d50": round(float(s.iloc[-1] / s.iloc[-50:].mean() - 1), 4)})

    return {
        "data_date": close.index[-1].strftime("%Y-%m-%d"),
        "chart_dates": dates,
        "spy_series": [round(float(x), 2) for x in (spy_c / spy_c.iloc[0] * 100).values],
        "regime": regime(close[bench], cfg),
        "indices": indices,
        "group_order": GROUP_ORDER,
        "sectors": sectors_out,
        "stocks": stocks_out,
        "universe_size": int(len(liquid)),
    }
