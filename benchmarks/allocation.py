"""Synthetic fulfillment reservation. One receipt must reserve all 12 units."""
import json
import sys


def reserve(case, flags):
    if case == "routes":
        # A complete primary or secondary route needs a depot and a carrier.
        origin, carrier, backup, courier = flags
        return 12 if (origin and carrier) or (backup and courier) else 0
    if case == "quorum":
        # Five independent replicas each vote on one idempotent request.
        return 12 if sum(flags) >= 3 else 0
    if case == "shards":
        # Each mirrored warehouse partition holds four of the requested units.
        return sum(4 for i in (0, 2, 4) if flags[i] or flags[i + 1])
    raise ValueError("unapproved scenario")


if __name__ == "__main__":
    case, bits, _ = sys.argv[1].split(":")
    quantity = reserve(case, [bit == "1" for bit in bits])
    receipts = [quantity] if quantity == 12 else []
    print(json.dumps({"target": "PASS" if receipts else "FAIL",
                      "signature": None if receipts else "amount_mismatch",
                      "guards": {"captured_once": len(receipts) == 1,
                                 "correct_total": sum(receipts) == 12}}))
