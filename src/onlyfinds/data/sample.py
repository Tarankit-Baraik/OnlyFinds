"""User hash-sampling rule for build_dataset: keep a user iff int(md5(user_id)[:8], 16) % 10000 < round(pct * 100).

Whole users are kept or dropped, so sampled histories stay complete.
"""


def threshold(pct: float) -> int:
    return round(pct * 100)


def keep_user_sql(column: str, pct: float) -> str:
    return f"('0x' || md5({column})[1:8])::UBIGINT % 10000 < {threshold(pct)}"
