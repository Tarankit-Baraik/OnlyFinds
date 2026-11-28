import io

import pytest

import pipelines.download as dl

DATA = b"0123456789"


class Resp(io.BytesIO):
    def __init__(self, body, status, headers):
        super().__init__(body)
        self.status, self.headers = status, headers


def fake_urlopen(status, body, headers, expect_range):
    def urlopen(req, timeout):
        assert req.headers.get("Range") == expect_range
        return Resp(body, status, headers)
    return urlopen


def test_resume_appends_from_partial(tmp_path, monkeypatch):
    dest = tmp_path / "f.gz"
    (tmp_path / "f.gz.part").write_bytes(DATA[:4])
    monkeypatch.setattr(dl, "urlopen", fake_urlopen(206, DATA[4:], {"Content-Range": "bytes 4-9/10"}, "bytes=4-"))
    dl.fetch("http://x", dest)
    assert dest.read_bytes() == DATA and not (tmp_path / "f.gz.part").exists()


def test_restart_when_range_ignored(tmp_path, monkeypatch):
    dest = tmp_path / "f.gz"
    (tmp_path / "f.gz.part").write_bytes(b"junk")
    monkeypatch.setattr(dl, "urlopen", fake_urlopen(200, DATA, {"Content-Length": "10"}, "bytes=4-"))
    dl.fetch("http://x", dest)
    assert dest.read_bytes() == DATA


def test_short_download_raises_and_keeps_part(tmp_path, monkeypatch):
    dest = tmp_path / "f.gz"
    monkeypatch.setattr(dl, "urlopen", fake_urlopen(200, DATA[:6], {"Content-Length": "10"}, None))
    with pytest.raises(OSError, match="expected 10"):
        dl.fetch("http://x", dest)
    assert not dest.exists() and (tmp_path / "f.gz.part").read_bytes() == DATA[:6]
