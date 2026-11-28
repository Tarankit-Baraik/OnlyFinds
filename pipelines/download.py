"""Stream-download raw Amazon Reviews 2023 files for one category. Resumable; sha256 recorded.

Usage: python pipelines/download.py --category All_Beauty [--out data/raw]
"""

import argparse
import json
import re
import shutil
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from onlyfinds.data.provenance import sha256_file

# Handbook URL (datarepo.eng.ucsd.edu) returns 404 since the dataset moved; this is the current host.
BASE = "https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw"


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


def download(category: str, out: Path) -> dict[str, str]:
    out.mkdir(parents=True, exist_ok=True)
    sums_path = out / "checksums.json"
    sums = json.loads(sums_path.read_text()) if sums_path.exists() else {}
    for name, url in urls(category).items():
        dest = out / name
        if not dest.exists():
            print(f"downloading {url}")
            fetch(url, dest)
        sums[name] = sha256_file(dest)
        print(f"{name} sha256={sums[name]}")
    sums_path.write_text(json.dumps(sums, indent=2, sort_keys=True))
    return sums


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", required=True)
    ap.add_argument("--out", type=Path, default=Path("data/raw"))
    a = ap.parse_args()
    download(a.category, a.out)
