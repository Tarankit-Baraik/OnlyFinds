import gzip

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


def test_filter_lines_keeps_matching(tmp_path):
    lines = [b'{"user_id": "A", "parent_asin": "X"}\n', b'{"user_id": "B", "parent_asin": "Y"}\n']
    (tmp_path / "in.gz").write_bytes(gzip.compress(b"".join(lines)))
    dl.filter_lines(tmp_path / "in.gz", tmp_path / "out.gz", lambda line: dl.ASIN_RE.search(line).group(1) == b"X")
    out = (tmp_path / "out.gz").read_bytes()
    assert gzip.decompress(out) == lines[0]
    assert out[4:8] == bytes(4)  # no gzip timestamp, so the recorded sha256 is the same on every run
