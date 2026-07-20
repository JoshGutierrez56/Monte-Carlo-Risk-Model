"""Listed-real-estate market stress proxy using ORATS summary data.

This proxy may inform a scenario overlay.  It is not property NOI, loan, cap,
swaption, or cap/floor data and must not silently calibrate the core model.
"""
from __future__ import annotations

import os
import re

import pandas as pd
import requests


BASE_URL = "https://api.orats.io/datav2"
TOKEN_ENV = "ORATS_API_TOKEN"
_TICKER = re.compile(r"^[A-Z][A-Z0-9.-]{0,11}$")


def fetch_orats_reit_proxy(tickers: list[str], trade_date: str, token: str | None = None) -> dict:
    clean = tuple(dict.fromkeys(str(t).strip().upper() for t in tickers))
    if not clean or len(clean) > 10 or any(not _TICKER.fullmatch(ticker) for ticker in clean):
        raise ValueError("ORATS proxy requires 1-10 valid tickers")
    date = pd.Timestamp(trade_date).date().isoformat()
    token = token or os.environ.get(TOKEN_ENV) or os.environ.get("ORATS_TOKEN")
    if not token:
        raise RuntimeError(f"set {TOKEN_ENV} locally before a live ORATS request")
    try:
        response = requests.get(
            f"{BASE_URL}/hist/summaries",
            params={"ticker": ",".join(clean), "tradeDate": date, "token": token},
            timeout=30,
        )
    except requests.RequestException:
        raise RuntimeError("ORATS request failed before a response was received") from None
    if response.status_code == 401:
        raise RuntimeError("ORATS authentication failed")
    if not response.ok:
        raise RuntimeError(f"ORATS request failed with HTTP {response.status_code}")
    rows = response.json().get("data", [])
    if not isinstance(rows, list):
        raise ValueError("ORATS response data is not a list")
    frame = pd.DataFrame(rows)
    required = {"ticker", "tradeDate", "iv30d", "contango"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"ORATS summary missing fields: {sorted(missing)}")
    frame["ticker"] = frame["ticker"].astype(str).str.upper()
    frame["tradeDate"] = pd.to_datetime(frame["tradeDate"], errors="raise").dt.date.astype(str)
    frame["iv30d"] = pd.to_numeric(frame["iv30d"], errors="coerce")
    frame["contango"] = pd.to_numeric(frame["contango"], errors="coerce")
    frame = frame[
        frame["ticker"].isin(clean) & frame["tradeDate"].eq(date)
    ].dropna(subset=["iv30d"])
    if frame.empty:
        raise ValueError("ORATS returned no listed-real-estate summaries")
    if frame.duplicated(["ticker", "tradeDate"]).any():
        raise ValueError("duplicate ORATS ticker/date summaries")
    if (~frame["iv30d"].between(0.0, 500.0, inclusive="neither")).any():
        raise ValueError("ORATS returned invalid implied volatility")
    iv = frame["iv30d"].where(frame["iv30d"] <= 1.0, frame["iv30d"] / 100.0)
    return {
        "data_boundary": "ORATS listed-real-estate ETF proxy; not direct CRE or rate-option calibration",
        "trade_date": date,
        "tickers_requested": list(clean),
        "tickers_observed": sorted(frame["ticker"].unique().tolist()),
        "median_iv30d": float(iv.median()),
        "median_contango": float(frame["contango"].median()),
    }
