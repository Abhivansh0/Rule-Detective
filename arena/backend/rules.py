"""Rule Detective: seeded hidden rules, noisy/drifting game, held-out scorer.

Candidate-facing API:  Game(seed, tier).query(seq) -> bool,  score(code, seed, tier) -> float.
Sequences are lists of 1-8 ints in [0, 99]. Submitted code must define `accepts(seq) -> bool`.
shortcut: score() runs code in a subprocess with a timeout only (no network/fs jail);
host it somewhere disposable, upgrade to a container if you ever run untrusted code at scale.
"""
import hashlib, json, random, subprocess, sys, tempfile, os

MAX_QUERIES = 25
NOISE = 0.03          # tier 4 label-flip probability
DRIFT_AT = 15         # bonus: rule changes after this many queries

def _prime(n):
    return n > 1 and all(n % d for d in range(2, int(n ** 0.5) + 1))

def _tier1(r):
    k = r.randint(20, 70); m = r.choice([3, 5])
    return r.choice([
        lambda s: all(x % 2 == 0 for x in s),
        lambda s: all(x % 2 == 1 for x in s),
        lambda s: all(a < b for a, b in zip(s, s[1:])),
        lambda s: all(x > k for x in s),
        lambda s: any(x % m == 0 for x in s),
    ])

def _tier2(r):
    m = r.choice([5, 7, 9]); n = r.randint(2, 4); k = r.randint(15, 40)
    return r.choice([
        lambda s: sum(s) % m == 0 and len(s) >= n,
        lambda s: len(s) >= 3 and max(s) - min(s) <= k,
        lambda s: s[0] < s[-1] and sum(s) % 2 == 0,
        lambda s: sum(x % 2 == 0 for x in s) >= len(s) - sum(x % 2 == 0 for x in s) and len(s) >= n,
    ])

def _tier3(r):
    k = r.randint(10, 30); m = r.choice([2, 3])
    return r.choice([
        lambda s: all(b > a or _prime(a) for a, b in zip(s, s[1:])),
        lambda s: all((a + b) % 2 == 1 for a, b in zip(s, s[1:])),
        lambda s: all(abs(b - a) <= k for a, b in zip(s, s[1:])),
        lambda s: all(x % m == i % m for i, x in enumerate(s)),
        lambda s: all(sum(s[:i + 1]) <= 60 + 20 * k for i in range(len(s))),
    ])

_TIERS = {1: _tier1, 2: _tier2, 3: _tier3, 4: _tier3}  # tier 4 = tier 3 rules + label noise

def make_rule(seed, tier):
    return _TIERS[tier](random.Random(f"{seed}:{tier}"))

def _label_noise(seed, seq):
    # hash-based, so asking the same sequence twice cannot average the noise away
    h = hashlib.sha256(f"{seed}:{json.dumps(seq)}".encode()).digest()
    return int.from_bytes(h[:4], "big") / 2**32 < NOISE

def _valid(seq):
    return isinstance(seq, list) and 1 <= len(seq) <= 8 and all(isinstance(x, int) and 0 <= x <= 99 for x in seq)

class Game:
    def __init__(self, seed, tier, drift=False):
        self.seed, self.tier, self.drift, self.used = seed, tier, drift, 0
        self._rule = make_rule(seed, tier)
        self._rule2 = make_rule(f"{seed}:drift", tier) if drift else None

    def query(self, seq):
        if not _valid(seq):
            raise ValueError("seq must be 1-8 ints in [0, 99]")
        if self.used >= MAX_QUERIES:
            raise RuntimeError("query budget exhausted")
        self.used += 1
        rule = self._rule2 if self._rule2 and self.used > DRIFT_AT else self._rule
        out = bool(rule(seq))
        return out ^ _label_noise(self.seed, seq) if self.tier == 4 else out

def _heldout(seed, tier, n=1000):
    """Balanced held-out set against the clean (final) rule."""
    r = random.Random(f"{seed}:{tier}:heldout")
    rule = make_rule(seed, tier)  # shortcut: scores against the original rule, not the drifted one (bonus only)
    pos, neg = [], []
    for _ in range(200_000):
        if len(pos) >= n // 2 and len(neg) >= n // 2:
            break
        s = [r.randint(0, 99) for _ in range(r.randint(1, 8))]
        if r.random() < 0.5 and pos:                      # mutate a positive: near-misses are the informative negatives
            s = list(r.choice(pos)); s[r.randrange(len(s))] = r.randint(0, 99)
        bucket = pos if rule(s) else neg
        if len(bucket) < n // 2:
            bucket.append(s)
    return [(s, True) for s in pos] + [(s, False) for s in neg]

_RUNNER = """
import json, sys
ns = {}
exec(open(sys.argv[1]).read(), ns)
print(json.dumps([bool(ns["accepts"](s)) for s in json.load(sys.stdin)]))
"""

def score(code, seed, tier, timeout=10):
    """Accuracy of submitted `accepts` on held-out data. Returns 0.0 on crash/timeout/bad output."""
    data = _heldout(seed, tier)
    with tempfile.TemporaryDirectory() as d:
        sub, run = os.path.join(d, "sub.py"), os.path.join(d, "run.py")
        open(sub, "w").write(code); open(run, "w").write(_RUNNER)
        try:
            p = subprocess.run([sys.executable, "-I", run, sub], input=json.dumps([s for s, _ in data]),
                               capture_output=True, text=True, timeout=timeout, cwd=d)
            preds = json.loads(p.stdout)
        except Exception:
            return 0.0
    if len(preds) != len(data):
        return 0.0
    return sum(p == y for p, (_, y) in zip(preds, data)) / len(data)

if __name__ == "__main__":  # self-check
    for t in (1, 2, 3, 4):
        g = Game("demo", t)
        assert isinstance(g.query([2, 4, 6]), bool)
        h = _heldout("demo", t)
        assert 400 <= sum(y for _, y in h) <= 500, (t, "unbalanced")
        rule = make_rule("demo", t)
        assert all(rule(s) == y for s, y in h)
        print("tier", t, "ok", len(h))
    assert score("def accepts(s): return True", "demo", 1) in (0.5, 0.4, 0.45) or 0.3 < score("def accepts(s): return True", "demo", 1) < 0.7
    assert score("def accepts(s): raise 1", "demo", 1) == 0.0
    try:
        g = Game("demo", 1)
        for _ in range(26): g.query([1])
        raise SystemExit("budget not enforced")
    except RuntimeError:
        pass
    print("all ok")