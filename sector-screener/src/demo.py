"""示範數據：完全虛構，只用嚟測試同睇 dashboard 樣。代號全部以 X 開頭，避免撞真股票。"""
import numpy as np
import pandas as pd

from .industries import INDUSTRIES

# 示範情境：大市近 5 星期跌約 8%，最近幾日反彈。部分板塊逆市轉強。
STRONG = {"semis": 0.0016, "aerodef": 0.0012, "banks": 0.0010, "software": 0.0008, "medtech": 0.0005}
WEAK = {"retail": -0.0012, "autos": -0.0015, "travel": -0.0010, "homebuild": -0.0008}
TURNING = {"energy", "biotech"}  # 前期弱、近 15 日轉強，用嚟示範排名急升


def make(days=300, seed=7, end="2026-12-04"):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(end=end, periods=days)
    mret = rng.normal(0.0005, 0.009, days)
    mret[-30:-6] += -0.0045
    mret[-6:] += 0.004
    spy = 500 * np.cumprod(1 + mret)

    close, vol = {"SPY": spy}, {"SPY": np.full(days, 8e7)}
    close["QQQ"] = 420 * np.cumprod(1 + mret * 1.2 + rng.normal(0, 0.003, days))
    close["IWM"] = 210 * np.cumprod(1 + mret * 1.3 + rng.normal(0, 0.004, days))
    for k in ("QQQ", "IWM"):
        vol[k] = np.full(days, 4e7)

    uni = []
    for ind_id, _name, group, _etf, _k in INDUSTRIES:
        beta_s = 0.55 if group == "防守" else rng.uniform(0.9, 1.4)
        alpha = np.zeros(days)
        if ind_id in STRONG:
            alpha[-60:] = STRONG[ind_id]
        if ind_id in WEAK:
            alpha[-60:] = WEAK[ind_id]
        if ind_id in TURNING:
            alpha[-80:-15] = -0.0012
            alpha[-15:] = 0.0030
        sfac = rng.normal(0, 0.0025, days) + alpha
        for j in range(int(rng.integers(6, 14))):
            sym = f"X{ind_id[:3].upper()}{j:02d}"
            b = beta_s * rng.uniform(0.75, 1.25)
            ret = b * mret + sfac + rng.normal(0, 0.012, days)
            p = rng.uniform(15, 300) * np.cumprod(1 + ret)
            v = rng.uniform(3e5, 5e6) * np.exp(rng.normal(0, 0.3, days))
            if ind_id in STRONG:
                v = np.where(ret < 0, v * 0.7, v * 1.2)
            close[sym], vol[sym] = p, v
            uni.append({"symbol": sym, "index": "demo", "gics_sector": "", "label": "",
                        "exchange": "", "industry": ind_id})

    c = pd.DataFrame(close, index=dates)
    v = pd.DataFrame(vol, index=dates)
    px = {"close": c, "high": c * 1.01, "low": c * 0.99, "volume": v}
    return px, pd.DataFrame(uni)
