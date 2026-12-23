from .contracts import Snapshot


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
