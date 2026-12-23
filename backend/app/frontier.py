from .contracts import Candidate


def minimal(family):
    return [x for x in family if not any(y != x and y & x == y for y in family)]


def alternatives(rows, keys, *, triggers=False):
    origin = (1 << len(keys)) - 1 if triggers else 0
    verdict = "REPRODUCED" if triggers else "VERIFIED"
    family = [r.mask ^ origin for r in rows if r.verdict == verdict]
    result = []
    for delta in minimal(family):
        mask = delta ^ origin
        back = {k: mask ^ (1 << i) for i, k in enumerate(keys) if delta & (1 << i)}
        result.append(Candidate(changes=list(back), mask=mask, reversals=back))
    return sorted(result, key=lambda a: (len(a.changes), a.changes))
