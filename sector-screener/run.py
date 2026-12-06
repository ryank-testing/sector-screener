"""每日主程式。

用法：
  python run.py          # 真數據（Yahoo Finance）
  python run.py --demo   # 示範數據，唔使上網
"""
import argparse
import json
from pathlib import Path

import yaml

from src import compute, data

ROOT = Path(__file__).parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="用虛構示範數據")
    ap.add_argument("--out", default=str(ROOT / "site" / "data" / "latest.json"))
    args = ap.parse_args()

    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    bench = cfg["benchmark"]

    if args.demo:
        from src import demo
        px, uni = demo.make()
    else:
        cache = ROOT / "cache"
        uni = data.build_universe(cache)
        from src.industries import INFO
        etfs = sorted({v["etf"] for v in INFO.values()})
        symbols = sorted(set(uni["symbol"]) | set(cfg["reference_indices"]) | {bench} | set(etfs))
        print(f"下載 {len(symbols)} 隻代號嘅價格…")
        px = data.download_prices(symbols, cfg["history_days"])
        # 先用流動性篩走冷門股，再幫剩低冇行業嘅 Nasdaq 股補行業
        st = compute.stock_metrics(px, bench, cfg)
        uc = cfg["universe"]
        liquid = set(st[(st["valid"]) & (st["price"] >= uc["min_price"])
                        & (st["dollar_vol"] >= uc["min_dollar_volume"])].index)
        need = sorted(set(uni.loc[uni["industry"] == "", "symbol"]) & liquid)
        print(f"補行業分類：{len(need)} 隻")
        uni = data.fill_missing_industries(uni, need, cache)

    result = compute.run_all(px, uni, cfg, bench)
    from src import macro
    try:
        result["macro"] = macro.demo() if args.demo else macro.fetch()
    except Exception as e:  # noqa: BLE001  宏觀失敗唔影響主畫面
        print("宏觀欄計唔到：", e)
        result["macro"] = None
    result.update({
        "generated_at": data.now_utc(),
        "demo": bool(args.demo),
        "lookbacks": cfg["lookbacks"],
        "default_lookback": cfg["default_lookback"],
        "long_lookback": cfg["long_lookback"],
        "rank_change": cfg["rank_change"],
        "top_n": cfg["top_stocks_per_sector"],
        "inflow_count": cfg["inflow_count"],
    })
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    print(f"完成：{len(result['sectors'])} 個板塊，{len(result['stocks'])} 隻股票 → {out}")


if __name__ == "__main__":
    main()
