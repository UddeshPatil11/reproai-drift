"""Controlled synthetic payment faults. No I/O other than the trial report."""
import json
import sys
from datetime import datetime, timedelta, timezone


def charge(case, flags, attempt):
    a, b, c = (flags + [False, False])[:3]
    if case == "single":
        return 900 if a else 1000
    if case == "pair":
        return 1000 if not a and not b else 900
    if case == "triple":
        return 1000 if not (a or b or c) else 900
    if case == "timezone":
        instant = datetime(2026, 1, 1, 23, 30, tzinfo=timezone.utc)
        day = instant.astimezone(timezone(timedelta(hours=0 if a else 2))).day
        # Formatting the receipt (b) must not affect the discount.
        return 900 if day == 1 else 1000
    if case == "independent":
        return 900 + (0 if a else 50) + (0 if b else 100)
    if case == "parity":
        return 900 if sum(flags) % 2 else 1000
    if case == "fallback":
        return 900 if a or (b and c) else 1000
    if case == "unrelated":
        if a and not b:
            raise LookupError("price feed")
        return 900 if b else 1000
    if case == "unstable":
        return 900 if b or (a and attempt == 1) else 1000
    raise ValueError("unknown case")


if __name__ == "__main__":
    case, bits, attempt = sys.argv[1].split(":")
    try:
        amount = charge(case, [bit == "1" for bit in bits], int(attempt))
        signature = None if amount == 900 else "amount_mismatch"
    except LookupError:
        signature = "price_feed_unavailable"
    ledger = [] if signature else [amount]
    print(json.dumps({"target": "FAIL" if signature else "PASS", "signature": signature,
                      "guards": {"captured_once": len(ledger) == 1,
                                 "correct_total": sum(ledger) == 900}}))
