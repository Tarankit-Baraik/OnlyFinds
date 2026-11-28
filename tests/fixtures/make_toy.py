"""Deterministic toy dataset in Amazon Reviews 2023 raw format (jsonl.gz) for fast tests.

200 users, 300 items, 6 top categories x 3 subcategories, 12 months of ms timestamps.
Planted structure: items come in partner pairs (2k, 2k+1) sharing a subcategory; buying one makes
buying its partner next likely. Popularity is Zipf-like. Repeated (user, item) pairs occur, and
leakage-prone meta fields (average_rating, rating_number, bought_together) are present so the
pipeline must drop them.

Usage: python tests/fixtures/make_toy.py OUT_DIR
"""

import gzip
import json
import random
import sys
from datetime import UTC, datetime
from pathlib import Path

CATEGORY = "Toy"
N_USERS, N_ITEMS, N_CATS, N_SUBS = 200, 300, 6, 3
START_MS = int(datetime(2022, 1, 1, tzinfo=UTC).timestamp() * 1000)
YEAR_MS = 365 * 24 * 3600 * 1000


def item_cat(i: int) -> int:
    return (i // 2) % N_CATS


def item_sub(i: int) -> int:
    return (i // (2 * N_CATS)) % N_SUBS


def partner(i: int) -> int:
    return i ^ 1


def _write(path: Path, rows: list[dict]) -> None:
    with open(path, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        for row in rows:
            gz.write((json.dumps(row) + "\n").encode())


def make_toy(out_dir: str | Path, seed: int = 42) -> tuple[Path, Path]:
    """Write {CATEGORY}.jsonl.gz and meta_{CATEGORY}.jsonl.gz to out_dir; return (reviews, meta) paths."""
    rng = random.Random(seed)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    asins = [f"B0TOY{i:05d}" for i in range(N_ITEMS)]
    weight = [1 / (1 + r) ** 0.8 for r in rng.sample(range(N_ITEMS), N_ITEMS)]
    by_cat = [[i for i in range(N_ITEMS) if item_cat(i) == c] for c in range(N_CATS)]

    meta = [
        {
            "main_category": "Toy Store",
            "title": "" if i % 50 == 7 else f"Toy item {i} cat{item_cat(i)} sub{item_sub(i)}",
            "average_rating": round(rng.uniform(1, 5), 1),
            "rating_number": rng.randint(0, 5000),
            "features": [f"feature {item_cat(i)}-{item_sub(i)}", f"variant {i % 4}"],
            "description": [f"Description of toy item {i}."],
            "price": None if i % 10 == 3 else round(rng.uniform(5, 200), 2),
            "images": [],
            "videos": [],
            "store": f"Store{i % 20:02d}",
            "categories": [CATEGORY, f"Cat{item_cat(i)}", f"Cat{item_cat(i)} Sub{item_sub(i)}"],
            "details": {},
            "parent_asin": asin,
            "bought_together": None,
        }
        for i, asin in enumerate(asins)
    ]

    reviews = []
    for _ in range(N_USERS):
        user_id = f"TOYU{rng.getrandbits(48):012X}"
        pool = [j for c in rng.sample(range(N_CATS), rng.choice((1, 2))) for j in by_cat[c]]
        n = min(5 + int(rng.expovariate(1 / 10)), 60)
        bought, last = set(), None
        for t in sorted(rng.randrange(YEAR_MS) for _ in range(n)):
            if last is not None and partner(last) not in bought and rng.random() < 0.5:
                i = partner(last)
            elif rng.random() < 0.8:
                i = rng.choices(pool, weights=[weight[j] for j in pool])[0]
            else:
                i = rng.choices(range(N_ITEMS), weights=weight)[0]
            bought.add(i)
            last = i
            reviews.append({
                "rating": float(rng.choices([1, 2, 3, 4, 5], weights=[1, 1, 2, 4, 6])[0]),
                "title": "Toy review",
                "text": "Toy review text.",
                "images": [],
                "asin": asins[i],
                "parent_asin": asins[i],
                "user_id": user_id,
                "timestamp": START_MS + t,
                "helpful_vote": rng.randint(0, 20),
                "verified_purchase": rng.random() < 0.9,
            })

    reviews_path, meta_path = out / f"{CATEGORY}.jsonl.gz", out / f"meta_{CATEGORY}.jsonl.gz"
    _write(reviews_path, reviews)
    _write(meta_path, meta)
    return reviews_path, meta_path


if __name__ == "__main__":
    print(*make_toy(sys.argv[1]), sep="\n")
