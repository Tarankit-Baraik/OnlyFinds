import gzip
import hashlib
import io

import duckdb

import pipelines.download as dl
from onlyfinds.data.sample import keep_user, keep_user_sql


def test_python_and_sql_sampling_agree():
    users = [f"USER{i:05d}" for i in range(2000)]
    con = duckdb.connect()
    con.execute("CREATE TABLE u AS SELECT unnest(?) AS user_id", [users])
    sql = {r[0] for r in con.execute(f"SELECT user_id FROM u WHERE {keep_user_sql('user_id', 25)}").fetchall()}
    assert sql == {u for u in users if keep_user(u, 25)}
    assert 0.2 < len(sql) / len(users) < 0.3


def test_stream_filter_keeps_matching_lines_and_hashes_source(tmp_path, monkeypatch):
    lines = [b'{"user_id": "A", "parent_asin": "X"}\n', b'{"user_id": "B", "parent_asin": "Y"}\n']
    body = gzip.compress(b"".join(lines))
    monkeypatch.setattr(dl, "urlopen", lambda url, timeout: io.BytesIO(body))
    src = dl.stream_filter("http://x", tmp_path / "out.jsonl.gz", lambda line: b'"A"' in line)
    assert gzip.decompress((tmp_path / "out.jsonl.gz").read_bytes()) == lines[0]
    assert src == hashlib.sha256(body).hexdigest()
