"""Stream-download raw Amazon Reviews 2023 files for one category; sha256 recorded in checksums.json.

Full raw (resumable): python pipelines/download.py --category Video_Games
5-core: python pipelines/download.py --category Electronics --five-core
  fetches the benchmark ratings CSV, then streams meta keeping only rows for its items (full meta never stored).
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

# Handbook URL (datarepo.eng.ucsd.edu) returns 404 since the dataset moved; this is the current host.
BASE = "https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw"
BENCH = "https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/benchmark/5core/rating_only"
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


def five_core_asins(path: Path) -> set[bytes]:
    with gzip.open(path, "rb") as f:
        header = next(f).strip()
        if header != b"user_id,parent_asin,rating,timestamp":
            raise ValueError(f"{path}: unexpected 5-core header {header!r}")
        return {line.split(b",", 2)[1] for line in f}


def download(category: str, out: Path, five_core: bool = False) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    sums_path = out / "checksums.json"
    sums = json.loads(sums_path.read_text()) if sums_path.exists() else {}
    (r_name, r_url), (m_name, m_url) = urls(category).items()
    if five_core:
        r_name, r_url = f"{category}.5core.csv.gz", f"{BENCH}/{category}.csv.gz"
    elif sums.get(m_name, {}).get("filtered_to"):
        raise ValueError(f"{out / m_name} is filtered to 5-core items; delete it before a full download")
    if not (out / r_name).exists():
        print(f"downloading {r_url}")
        fetch(r_url, out / r_name)
        sums[r_name] = {}
    if not (out / m_name).exists():
        if five_core:
            asins = five_core_asins(out / r_name)
            print(f"streaming {m_url} (keeping meta for {len(asins)} 5-core items)")
            src = stream_filter(m_url, out / m_name, lambda line: ASIN_RE.search(line).group(1) in asins)
            sums[m_name] = {"source_sha256": src, "filtered_to": r_name}
        else:
            print(f"downloading {m_url}")
            fetch(m_url, out / m_name)
            sums[m_name] = {}
    for name in (r_name, m_name):
        sums[name] = sums.get(name, {}) | {"sha256": sha256_file(out / name)}
        print(f"{name} {sums[name]}")
    sums_path.write_text(json.dumps(sums, indent=2, sort_keys=True))
    return sums


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", required=True)
    ap.add_argument("--out", type=Path, default=Path("data/raw"))
    ap.add_argument("--five-core", action="store_true", help="UCSD 5-core ratings CSV + meta for its items only")
    a = ap.parse_args()
    download(a.category, a.out, a.five_core)
