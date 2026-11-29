import gzip
import hashlib
import io

import duckdb
import pytest

import pipelines.download as dl
from onlyfinds.data.sample import keep_user_sql


def test_sql_sampling_keeps_expected_share():
    users = [f"USER{i:05d}" for i in range(2000)]
    con = duckdb.connect()
    con.execute("CREATE TABLE u AS SELECT unnest(?) AS user_id", [users])
    kept = con.execute(f"SELECT count(*) FROM u WHERE {keep_user_sql('user_id', 25)}").fetchone()[0]
    assert 0.2 < kept / len(users) < 0.3


def test_five_core_asins(tmp_path):
    path = tmp_path / "x.csv.gz"
    path.write_bytes(gzip.compress(b"user_id,parent_asin,rating,timestamp\nU1,A1,5.0,1\nU2,A2,4.0,2\nU3,A1,3.0,3\n"))
    assert dl.five_core_asins(path) == {b"A1", b"A2"}
    path.write_bytes(gzip.compress(b"bad,header\n"))
    with pytest.raises(ValueError, match="header"):
        dl.five_core_asins(path)


def test_stream_filter_keeps_matching_lines_and_hashes_source(tmp_path, monkeypatch):
    lines = [b'{"user_id": "A", "parent_asin": "X"}\n', b'{"user_id": "B", "parent_asin": "Y"}\n']
    body = gzip.compress(b"".join(lines))
    monkeypatch.setattr(dl, "urlopen", lambda url, timeout: io.BytesIO(body))
    src = dl.stream_filter("http://x", tmp_path / "out.jsonl.gz", lambda line: b'"A"' in line)
    assert gzip.decompress((tmp_path / "out.jsonl.gz").read_bytes()) == lines[0]
    assert src == hashlib.sha256(body).hexdigest()
