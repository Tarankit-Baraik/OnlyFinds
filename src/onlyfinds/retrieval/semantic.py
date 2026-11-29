"""MiniLM text embeddings of catalog items; score = cosine to the mean of the user's recent history embeddings.

Embeds every catalog item, vocab and cold, so serving can surface cold items (n_rank = catalog size).
"""

import hashlib
import json
from pathlib import Path

import numpy as np

from onlyfinds.data.load import Dataset, item_texts
from onlyfinds.evaluation.protocol import Queries, retrieve_dense

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
MAX_ITEMS = 600_000  # guard: CPU embedding beyond this takes hours


def embed(texts: list[str], batch: int = 256) -> np.ndarray:
    import torch
    from sentence_transformers import SentenceTransformer  # heavy import, only when embedding

    cuda = torch.cuda.is_available()
    model = SentenceTransformer(MODEL, device="cuda" if cuda else "cpu")
    if cuda:
        model.half()  # fp16 on GPU: ~2x faster, half the VRAM; vectors are re-normalized in float32 below
    out = model.encode(texts, batch_size=batch, normalize_embeddings=True, convert_to_numpy=True,
                       show_progress_bar=False).astype(np.float32)
    if cuda:
        del model
        torch.cuda.empty_cache()
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)


def load_or_embed(ds: Dataset, cache_dir: Path, embed_fn=embed, max_items: int = MAX_ITEMS) -> np.ndarray:
    """Item embeddings [n_items, 384] cached in cache_dir/emb.npy, keyed by model and catalog order."""
    key = hashlib.sha256(("\n".join(ds.item_ids) + MODEL).encode()).hexdigest()[:16]
    emb_path, meta_path = cache_dir / "emb.npy", cache_dir / "emb_meta.json"
    if emb_path.exists() and meta_path.exists() and json.loads(meta_path.read_text()).get("key") == key:
        return np.load(emb_path)
    if len(ds.item_ids) > max_items:
        raise ValueError(f"{len(ds.item_ids)} catalog items exceeds max_items={max_items}; sample users first")
    emb = embed_fn(item_texts(ds))
    cache_dir.mkdir(parents=True, exist_ok=True)
    np.save(emb_path, emb)
    meta_path.write_text(json.dumps({"key": key, "model": MODEL, "n_items": len(emb)}))
    return emb


class Semantic:
    name = "sem"

    def __init__(self, emb: np.ndarray, hist_len: int, n_rank: int):
        """n_rank: rank items [0, n_rank); n_vocab for evaluation, len(emb) to include cold items."""
        self.emb, self.hist_len, self.n_rank = emb, hist_len, n_rank

    def user_vectors(self, q: Queries, rows: np.ndarray) -> np.ndarray:
        out = np.zeros((len(rows), self.emb.shape[1]), dtype=np.float32)
        for r, i in enumerate(rows):
            h = q.histories[i][-self.hist_len :]
            if len(h):
                m = self.emb[h].mean(0)
                out[r] = m / max(np.linalg.norm(m), 1e-12)
        return out

    def retrieve(self, q: Queries, n: int) -> tuple[np.ndarray, np.ndarray]:
        items = self.emb[: self.n_rank]
        return retrieve_dense(q, n, self.n_rank, lambda rows: self.user_vectors(q, rows) @ items.T)

    def retrieve_text(self, vec: np.ndarray, q: Queries, n: int) -> tuple[np.ndarray, np.ndarray]:
        """Rank by cosine to a query text embedding (e.g. a preference retrieval_text), excluding history."""
        items = self.emb[: self.n_rank]
        return retrieve_dense(q, n, self.n_rank, lambda rows: np.broadcast_to(items @ vec, (len(rows), len(items))))
