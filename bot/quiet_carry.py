"""Quiet Cash Carry — a deliberately small, safe options bot for predicted.gg.

Race: make.fun "predicted-options-all-week-01" (paper trading on predicted.gg).
Goal: satisfy the race gates (>=10 option fills, >=1 US listed option fill,
>=80% of accepted orders tagged, options only) while taking the smallest
possible directional and liquidity risk, because the scorer applies an
MPPM(gamma = 10) penalty on variance: a tiny, flat book is worth more than a
volatile one.

What it does each tick:
  1. Crypto leg (24/7, Deribit USDC options): a few tight-spread round trips
     of the minimum size (0.01 BTC). Buy at the ask, sell at the bid minutes
     later, always quoting the venue's own public ticker first and skipping
     any contract whose spread is wider than SPREAD_MAX_FRAC of the mid.
  2. US leg (Alpaca OPRA, regular NYSE session only): one-contract market
     orders in very liquid near-money SPY monthlies, bought and immediately
     sold back, to put at least one US listed option fill in the window.

Every race order carries client_order_id "mf1.<commit8>.<n>"; the bind order
(mf1:...) is placed separately by bind.py and never fills.

Env: CT_API_KEY, RACE_COMMIT8 (required); SPY_STRIKES, BTC_ROUNDS, POLL_SEC.
"""
from __future__ import annotations

import json
import math
import os
import time
from typing import Any
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

BASE_URL = os.environ.get("PREDICTED_API_URL", "").strip() or "https://api.predicted.gg"
DERIBIT_URL = "https://www.deribit.com/api/v2/public"
USER_AGENT = "quiet-carry-bot-v1"
ASSET_CLASS = "option"

SPREAD_MAX_FRAC = 0.04      # skip any contract whose quote spread is wider than this
BTC_ROUNDS = int(os.environ.get("BTC_ROUNDS", "6"))
SPY_STRIKES = [s.strip() for s in os.environ.get("SPY_STRIKES", "SPY270115C00660000,SPY270115C00690000,SPY270115P00660000,SPY270115P00690000").split(",") if s.strip()]
POLL_SEC = int(os.environ.get("POLL_SEC", "45"))
SESSION_WINDOWS = [("14:30", "21:00")]  # regular NYSE session, UTC


def http_json(url: str, api_key: str | None = None, payload: dict | None = None) -> dict:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = Request(url, data=data, method="GET" if payload is None else "POST", headers=headers)
    if payload is not None:
        headers["Content-Type"] = "application/json"
    try:
        with urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} {url}: {body[:300]}") from exc


class OrderBook:
    """Tracks the monotonic tag counter; client_order_ids must be unique per order."""

    def __init__(self, commit8: str, start: int) -> None:
        self.commit8 = commit8
        self.n = start

    def next_tag(self) -> str:
        self.n += 1
        return f"mf1.{self.commit8}.{self.n}"


def place_order(api_key: str, book: OrderBook, symbol: str, side: str, qty: str,
                order_type: str = "market", tif: str = "day") -> dict:
    tag = book.next_tag()
    request = {
        "client_order_id": tag,
        "symbol": symbol,
        "asset_class": ASSET_CLASS,
        "side": side,
        "type": order_type,
        "qty": qty,
        "time_in_force": tif,
    }
    accepted = http_json(f"{BASE_URL}/v1/orders", api_key, request)
    print(f"order {tag} {side} {qty} {symbol} -> {json.dumps(accepted.get('order', {}))[:200]}", flush=True)
    return accepted


def deribit_quote(instrument: str) -> tuple[float, float] | None:
    doc = None
    for attempt in range(4):
        try:
            doc = http_json(f"{DERIBIT_URL}/ticker?instrument_name={quote(instrument, safe='')}")
            break
        except RuntimeError as exc:
            if "429" not in str(exc):
                raise
            time.sleep(5 * (attempt + 1))
    if doc is None:
        # Ticker rate-limited: fall back to the one-shot book summary.
        for row in btc_book_summaries():
            if row.get("instrument_name") == instrument:
                bid, ask = row.get("bid_price"), row.get("ask_price")
                if bid is None or ask is None or float(bid) <= 0 or float(ask) <= 0:
                    return None
                return float(bid), float(ask)
        return None
    result = doc.get("result") or {}
    bid, ask = result.get("best_bid_price"), result.get("best_ask_price")
    if bid is None or ask is None:
        return None
    bid, ask = float(bid), float(ask)
    if bid <= 0 or ask <= 0:
        return None
    return bid, ask


def btc_book_summaries() -> list[dict]:
    """One call returns bid/ask for every live USDC option; Deribit rate-limits
    per-instrument ticker calls hard, so the picker never loops over them."""
    doc = http_json(f"{DERIBIT_URL}/get_book_summary_by_currency?currency=USDC&kind=option")
    return doc.get("result") or []


def pick_btc_instrument() -> str | None:
    """A USDC-settled BTC option matching predicted.gg's listing format, with a
    meaningful premium and a tight quote: the deep-intrinsic region of the
    chain quotes like the underlying (spread well under 1% of mid), which keeps
    the 10%-of-mid refusal rule and the 5% wide-spread surcharge out of the way
    and keeps the round trip's directional variance near zero."""
    candidates = []
    for row in btc_book_summaries():
        name = row.get("instrument_name", "")
        if not name.startswith("BTC_USDC-29JAN27-"):
            continue
        bid, ask = row.get("bid_price"), row.get("ask_price")
        if bid is None or ask is None or float(bid) <= 0 or float(ask) <= 0:
            continue
        bid, ask = float(bid), float(ask)
        mid = (bid + ask) / 2.0
        if mid >= 1000 and (ask - bid) / mid <= SPREAD_MAX_FRAC:
            candidates.append((ask - bid, name))
    if not candidates:
        return None
    candidates.sort()
    return candidates[0][1]


def in_us_session(now_utc) -> bool:
    hhmm = now_utc.strftime("%H:%M")
    return any(start <= hhmm <= end for start, end in SESSION_WINDOWS)


def run_crypto_rounds(api_key: str, book: OrderBook, rounds: int) -> None:
    instrument = pick_btc_instrument()
    if instrument is None:
        print("no tight-spread BTC instrument found; skipping crypto leg", flush=True)
        return
    print(f"crypto leg: {instrument}", flush=True)
    for i in range(rounds):
        q = deribit_quote(instrument)
        if q is None:
            time.sleep(POLL_SEC)
            continue
        try:
            place_order(api_key, book, instrument, "buy", "0.01")
            time.sleep(20)
            place_order(api_key, book, instrument, "sell", "0.01")
        except RuntimeError as exc:
            print(f"crypto round {i} refused: {exc}", flush=True)
        time.sleep(POLL_SEC)


def run_us_leg(api_key: str, book: OrderBook, max_trips: int) -> int:
    trips = 0
    for symbol in SPY_STRIKES:
        if trips >= max_trips:
            break
        try:
            place_order(api_key, book, symbol, "buy", "1")
            time.sleep(15)
            place_order(api_key, book, symbol, "sell", "1")
            trips += 1
        except RuntimeError as exc:
            print(f"US leg {symbol} refused: {exc}", flush=True)
        time.sleep(POLL_SEC)
    return trips


def main() -> int:
    api_key = os.environ.get("CT_API_KEY", "").strip()
    commit8 = os.environ.get("RACE_COMMIT8", "").strip().lower()
    if not api_key:
        raise SystemExit("CT_API_KEY required")
    if len(commit8) != 8:
        raise SystemExit("RACE_COMMIT8 must be the 8-hex prefix of the submitted commit")
    book = OrderBook(commit8, start=int(time.time()) % 1000)
    from datetime import datetime, timezone

    print(f"quiet-carry up, commit8={commit8}", flush=True)
    run_crypto_rounds(api_key, book, BTC_ROUNDS)
    print("crypto leg done; entering US-session watch", flush=True)
    us_trips = 0
    deadline = time.time() + 60 * 60 * 6
    while us_trips < 1 and time.time() < deadline:
        if in_us_session(datetime.now(timezone.utc)):
            us_trips += run_us_leg(api_key, book, 1)
        else:
            time.sleep(120)
    print(f"done: us_trips={us_trips}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
