import gzip
import json
from collections import defaultdict
from itertools import pairwise

from tests.fixtures.make_toy import N_CATS, YEAR_MS, make_toy


def read(path):
    with gzip.open(path, "rt") as f:
        return [json.loads(line) for line in f]


def test_toy_is_deterministic(tmp_path):
    a, b = make_toy(tmp_path / "a"), make_toy(tmp_path / "b")
    assert [p.read_bytes() for p in a] == [p.read_bytes() for p in b]


def test_toy_shape_and_structure(tmp_path):
    reviews_path, meta_path = make_toy(tmp_path)
    reviews, meta = read(reviews_path), read(meta_path)
    items = {m["parent_asin"]: i for i, m in enumerate(meta)}

    assert len(meta) == 300 and len(items) == 300
    assert len({r["user_id"] for r in reviews}) == 200
    assert len({m["categories"][1] for m in meta}) == N_CATS
    ts = [r["timestamp"] for r in reviews]
    assert min(ts) > 10**12 and max(ts) - min(ts) <= YEAR_MS  # Unix milliseconds, 12 months

    seqs = defaultdict(list)
    for r in reviews:
        seqs[r["user_id"]].append((r["timestamp"], items[r["parent_asin"]]))
    pairs = [(a[1], b[1]) for s in seqs.values() for a, b in pairwise(sorted(s))]
    partner_rate = sum(b == a ^ 1 for a, b in pairs) / len(pairs)
    assert partner_rate > 0.2  # planted co-purchase; chance level is ~1/300

    keys = [(r["user_id"], r["parent_asin"]) for r in reviews]
    assert len(set(keys)) < len(keys)  # repeated pairs exist for dedupe tests
