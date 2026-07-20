"""One bounded ORATS listed-real-estate proxy check."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from market_inputs import TOKEN_ENV, fetch_orats_reit_proxy


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--trade-date", default="2024-01-31")
    args = parser.parse_args()
    result = {
        "connection_attempted": False,
        "provider": "ORATS",
        "token_env": TOKEN_ENV,
        "tickers": ["VNQ", "IYR"],
        "trade_date": args.trade_date,
    }
    if args.live:
        result.update({"connection_attempted": True, "connection_succeeded": True})
        result["proxy"] = fetch_orats_reit_proxy(["VNQ", "IYR"], args.trade_date)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
