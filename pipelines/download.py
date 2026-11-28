"""Stream-download raw Amazon Reviews 2023 files for one category; sha256 recorded in checksums.json.

Full download (resumable): python pipelines/download.py --category Video_Games
Sampled (no full raw on disk): python pipelines/download.py --category Electronics --sample-pct 10
  keeps reviews of hash-sampled users (same rule as build_dataset) and meta rows for their items.
"""

import argparse
import gzip
import hashlib
import json
import re
import shutil
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from onlyfinds.data.provenance import sha256_file
from onlyfinds.data.sample import keep_user

# Handbook URL (datarepo.eng.ucsd.edu) returns 404 since the dataset moved; this is the current host.
BASE = "https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw"
USER_RE = re.compile(rb'"user_id":\s*"([^"]+)"')
ASIN_RE = re.compile(rb'"parent_asin":\s*"([^"]+)"')


def urls(category: str) -> dict[str, str]:
    return {
        f"{category}.jsonl.gz": f"{BASE}/review_categories/{category}.jsonl.gz",
        f"meta_{category}.jsonl.gz": f"{BASE}/meta_categories/meta_{category}.jsonl.gz",
    }


def fetch(url: str, dest: Path) -> None:
    """Download url to dest via dest.part, resuming a partial .part with an HTTP Range request."""
    part = dest.with_name(dest.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    req = Request(url, headers={"Range": f"bytes={have}-"} if have else {})
    try:
        resp = urlopen(req, timeout=60)
    except HTTPError as e:
        if e.code == 416 and have:  # range starts at EOF: .part already complete
            part.replace(dest)
            return
        raise
    with resp:
        if have and resp.status != 206:
            have = 0  # server ignored Range; restart from scratch
        m = re.search(r"/(\d+)$", resp.headers.get("Content-Range", ""))
        total = int(m.group(1)) if m else have + int(resp.headers["Content-Length"])
        with open(part, "ab" if have else "wb") as f:
            shutil.copyfileobj(resp, f, 1 << 20)
    if part.stat().st_size != total:
        raise OSError(f"{dest.name}: got {part.stat().st_size} bytes, expected {total}; rerun to resume")
    part.replace(dest)


class _Hashing:
    """Read-through wrapper that hashes every byte read."""

    def __init__(self, f):
        self.f, self.h = f, hashlib.sha256()

    def read(self, n=-1):
        b = self.f.read(n)
        self.h.update(b)
        return b


def stream_filter(url: str, dest: Path, keep) -> str:
    """Stream gzipped jsonl from url, write lines where keep(line) to gzipped dest; return source sha256.

    shortcut: not resumable (a failure restarts from zero); fine for one-off sampled pulls.
    """
    part = dest.with_name(dest.name + ".part")
    with urlopen(url, timeout=60) as resp, gzip.open(part, "wb") as out:
        src = _Hashing(resp)
        for line in gzip.GzipFile(fileobj=src):  # truncated stream raises EOFError
            if keep(line):
                out.write(line)
        while src.read(1 << 20):  # drain trailing bytes so the hash covers the whole file
            pass
    part.replace(dest)
    return src.h.hexdigest()


def download(category: str, out: Path, sample_pct: float = 100) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    sums_path = out / "checksums.json"
    sums = json.loads(sums_path.read_text()) if sums_path.exists() else {}
    files = urls(category)
    for name in files:
        had = sums.get(name, {}).get("sample_pct", 100)
        if (out / name).exists() and had != sample_pct:
            raise ValueError(f"{out / name} was sampled at {had}%, not {sample_pct}%; delete it first")

    if sample_pct >= 100:
        for name, url in files.items():
            if not (out / name).exists():
                print(f"downloading {url}")
                fetch(url, out / name)
                sums[name] = {}
    elif not all((out / name).exists() for name in files):
        asins: set[bytes] = set()

        def keep_review(line: bytes) -> bool:
            if keep_user(USER_RE.search(line).group(1), sample_pct):
                asins.add(ASIN_RE.search(line).group(1))
                return True
            return False

        (r_name, r_url), (m_name, m_url) = files.items()
        print(f"streaming {r_url} (keeping {sample_pct}% of users)")
        sums[r_name] = {"source_sha256": stream_filter(r_url, out / r_name, keep_review), "sample_pct": sample_pct}
        print(f"streaming {m_url} (keeping meta for {len(asins)} items)")
        src = stream_filter(m_url, out / m_name, lambda line: ASIN_RE.search(line).group(1) in asins)
        sums[m_name] = {"source_sha256": src, "sample_pct": sample_pct}

    for name in files:
        sums[name] = sums.get(name, {}) | {"sha256": sha256_file(out / name)}
        print(f"{name} {sums[name]}")
    sums_path.write_text(json.dumps(sums, indent=2, sort_keys=True))
    return sums


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", required=True)
    ap.add_argument("--out", type=Path, default=Path("data/raw"))
    ap.add_argument("--sample-pct", type=float, default=100)
    a = ap.parse_args()
    download(a.category, a.out, a.sample_pct)
