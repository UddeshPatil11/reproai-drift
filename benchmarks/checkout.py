"""S004 deterministic checkout. Runs only with synthetic data."""
import json
import sys


def checkout(coupon, express, ignore_mismatch, ledger):
    total = 1000 - (100 if coupon else 0)
    # Injected defect: express authorization uses the pre-discount amount.
    authorization = 1000 if express else total
    if authorization != total:
        if ignore_mismatch:
            return None  # false success without capturing payment
        return "amount_mismatch"
    ledger.append(total)
    return None


def guards(coupon, ledger):
    expected = 900 if coupon else 1000
    return {"captured_once": len(ledger) == 1, "correct_total": sum(ledger) == expected}


if __name__ == "__main__":
    coupon, express, ignore = (bit == "1" for bit in sys.argv[1])
    payments = []
    signature = checkout(coupon, express, ignore, payments)
    print(json.dumps({"target": "FAIL" if signature else "PASS",
                      "signature": signature, "guards": guards(coupon, payments)}))
