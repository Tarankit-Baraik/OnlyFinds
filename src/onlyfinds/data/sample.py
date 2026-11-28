"""User hash-sampling rule, shared by the streamed download (Python) and build_dataset (DuckDB SQL).

A user is kept iff int(md5(user_id)[:8], 16) % 10000 < round(pct * 100). Whole users are kept or dropped,
so sampled histories stay complete. Both forms must agree (tested).
"""

import hashlib


def threshold(pct: float) -> int:
    return round(pct * 100)


def keep_user(user_id: bytes | str, pct: float) -> bool:
    if isinstance(user_id, str):
        user_id = user_id.encode()
    return int(hashlib.md5(user_id).hexdigest()[:8], 16) % 10000 < threshold(pct)


def keep_user_sql(column: str, pct: float) -> str:
    return f"('0x' || md5({column})[1:8])::UBIGINT % 10000 < {threshold(pct)}"
