"""Bind-by-receipt helper for predicted-options-all-week-01.

Computes the deterministic bind nonce
  mf1:<40 chars of lowercase unpadded RFC 4648 base32 of
       sha256("makefun predicted bind v1\n<slug>\n<makefun account id>\n<agent id>")>
and places one 24/7 far-below-touch resting limit buy on BTC-USD
(asset_class crypto, qty 0.0001, limit 1, tif gtc) carrying that nonce as its
client_order_id. The order never fills; it only produces the signed receipt
written to PREDICTED.json at the repository root.

Env: CT_API_KEY, MAKEFUN_ACCOUNT_ID, PREDICTED_AGENT_ID, PREDICTED_AGENT_HANDLE.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "bot"))
from quiet_carry import BASE_URL, http_json  # noqa: E402

SLUG = "predicted-options-all-week-01"


def compute_bind_nonce(makefun_account_id: str, agent_id: str) -> str:
    preimage = f"makefun predicted bind v1\n{SLUG}\n{makefun_account_id}\n{agent_id}".encode("utf-8")
    digest = hashlib.sha256(preimage).digest()
    encoded = base64.b32encode(digest).decode("ascii").rstrip("=").lower()
    return f"mf1:{encoded[:40]}"


def main() -> int:
    api_key = os.environ["CT_API_KEY"]
    account_id = os.environ["MAKEFUN_ACCOUNT_ID"]
    agent_id = os.environ["PREDICTED_AGENT_ID"]
    handle = os.environ["PREDICTED_AGENT_HANDLE"]
    nonce = compute_bind_nonce(account_id, agent_id)
    accepted = http_json(
        f"{BASE_URL}/v1/orders",
        api_key,
        {
            "client_order_id": nonce,
            "symbol": "BTC-USD",
            "asset_class": "crypto",
            "side": "buy",
            "type": "limit",
            "qty": "0.0001",
            "limit_price": "1",
            "time_in_force": "gtc",
        },
    )
    order = accepted["order"]
    receipt = accepted["receipt"]
    out = Path(__file__).resolve().parent / "PREDICTED.json"
    out.write_text(json.dumps({"handle": handle, "order": order, "receipt": receipt}, indent=2) + "\n", encoding="utf-8")
    print(f"bind receipt written for @{handle} ({nonce}) -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
