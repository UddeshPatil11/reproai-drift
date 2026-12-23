from .contracts import Snapshot

WIDE = {
    "routes": ("a_depot", "b_carrier", "c_depot", "d_carrier"),
    "quorum": tuple(f"vote_{i}" for i in range(5)),
    "shards": tuple(f"warehouse_{i}" for i in range(6)),
}

FACTORS = {
    **WIDE,
    "single": ("discount",),
    "pair": ("correct_price", "standard_shipping"),
    "triple": ("correct_price", "domestic", "standard_shipping"),
    "timezone": ("billing_utc", "receipt_format"),
    "independent": ("correct_fee", "correct_tax"),
    "parity": ("discount_a", "discount_b", "discount_c"),
    "fallback": ("direct", "fallback_enabled", "fallback_ready"),
    "unrelated": ("feed", "local_price"),
    "unstable": ("cache", "stable_price"),
}


def snapshot(case):
    if case == "checkout":
        return checkout()
    keys = FACTORS[case]
    return Snapshot(working=dict.fromkeys(keys, True), failing=dict.fromkeys(keys, False))


def checkout():
    return Snapshot(
        working=dict(coupon=False, express=False, ignore_mismatch=True),
        failing=dict(coupon=True, express=True, ignore_mismatch=False),
    )


def compare(snapshot: Snapshot):
    g, f = snapshot.working, snapshot.failing
    if g.keys() != f.keys():
        raise ValueError("baseline key sets differ")
    keys = sorted(k for k in f if f[k] != g[k])
    if not 1 <= len(keys) <= 6:
        raise ValueError("require 1 to 6 differences")
    return keys


def assignment(snapshot, keys, mask):
    return snapshot.failing | {k: snapshot.working[k] for i, k in enumerate(keys)
                               if mask & (1 << i)}
