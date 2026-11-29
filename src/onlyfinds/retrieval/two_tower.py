"""Two-tower retrieval (torch), trained on W0 history-prefix -> next item with in-batch softmax + logQ.

Item tower: concat(ID 64, cat-leaf 16, price-bucket 8, text->64) -> MLP -> 64, L2-normalized.
User tower: mean-pool of the last hist_len history items' tower inputs -> MLP -> 64, L2-normalized.
Cold items (not in vocab) share one OOV id, so their text, category and price still count.
"""

import copy

import numpy as np
import torch
import torch.nn.functional as F
from torch import nn

from onlyfinds.config import SEED
from onlyfinds.data.load import Dataset
from onlyfinds.evaluation.protocol import Queries, retrieve_dense

PRICE_BUCKETS = 10


def item_features(ds: Dataset, emb: np.ndarray) -> dict[str, torch.Tensor]:
    idx = np.arange(len(ds.item_ids))
    pct = ds.item_price_pct
    bucket = np.where(np.isnan(pct), PRICE_BUCKETS, np.clip((np.nan_to_num(pct) * PRICE_BUCKETS).astype(int), 0, 9))
    return {
        "id": torch.from_numpy(np.where(idx < ds.n_vocab, idx, ds.n_vocab)),
        "cat": torch.from_numpy(np.where(ds.item_cat >= 0, ds.item_cat, len(ds.cat_names)).astype(np.int64)),
        "price": torch.from_numpy(bucket.astype(np.int64)),
        "text": torch.from_numpy(emb),
    }


def mlp(d_in: int, hidden: int, d_out: int) -> nn.Sequential:
    return nn.Sequential(nn.Linear(d_in, hidden), nn.ReLU(), nn.Linear(hidden, d_out))


class Towers(nn.Module):
    def __init__(self, n_vocab: int, n_cat: int, text_dim: int, d: int = 64, hidden: int = 128):
        super().__init__()
        self.id_emb = nn.Embedding(n_vocab + 1, 64)
        self.cat_emb = nn.Embedding(n_cat + 1, 16)
        self.price_emb = nn.Embedding(PRICE_BUCKETS + 1, 8)
        self.text_proj = nn.Linear(text_dim, 64)
        self.item_mlp, self.user_mlp = mlp(152, hidden, d), mlp(152, hidden, d)

    def inputs(self, f: dict, items: torch.Tensor) -> torch.Tensor:
        return torch.cat([self.id_emb(f["id"][items]), self.cat_emb(f["cat"][items]),
                          self.price_emb(f["price"][items]), self.text_proj(f["text"][items])], -1)

    def item_vec(self, f: dict, items: torch.Tensor) -> torch.Tensor:
        return F.normalize(self.item_mlp(self.inputs(f, items)), dim=-1)

    def user_vec(self, f: dict, hist: torch.Tensor) -> torch.Tensor:
        """hist: [b, L] catalog indices, -1 padded."""
        mask = (hist >= 0).unsqueeze(-1).float()
        x = (self.inputs(f, hist.clamp(min=0)) * mask).sum(1) / mask.sum(1).clamp(min=1)
        return F.normalize(self.user_mlp(x), dim=-1)


def history_tensor(histories: list[np.ndarray], hist_len: int) -> torch.Tensor:
    out = np.full((len(histories), hist_len), -1, dtype=np.int64)
    for r, h in enumerate(histories):
        h = h[-hist_len:]
        if len(h):
            out[r, -len(h):] = h
    return torch.from_numpy(out)


def training_examples(ds: Dataset, hist_len: int) -> tuple[np.ndarray, np.ndarray]:
    """W0 examples: (history [N, hist_len] int32 catalog idx -1 padded, target [N] vocab idx)."""
    starts = ds.user_start[ds.row_user()]
    g = np.flatnonzero((ds.inter_win == 0) & (ds.inter_item < ds.n_vocab) & (np.arange(len(ds.inter_item)) > starts))
    cols = g[:, None] - hist_len + np.arange(hist_len)[None, :]
    hist = np.where(cols >= starts[g][:, None], ds.inter_item[np.maximum(cols, 0)], -1)  # earlier rows are all W0
    return hist.astype(np.int32), ds.inter_item[g].astype(np.int64)  # int32 history: ~1 GB less at full scale


class TwoTower:
    name = "tt"

    def __init__(self, model: Towers, feats: dict, hist_len: int, n_rank: int):
        self.model, self.feats, self.hist_len, self.n_rank = model.eval(), feats, hist_len, n_rank
        with torch.no_grad():
            self.item_vecs = model.item_vec(feats, torch.arange(n_rank)).numpy()

    @classmethod
    def train(cls, ds: Dataset, emb: np.ndarray, hist_len: int, epochs: int = 10, batch: int = 1024,
              temp: float = 0.05, lr: float = 1e-3, eval_fn=None) -> tuple["TwoTower", list]:
        torch.manual_seed(SEED)
        rng = np.random.default_rng(SEED)
        feats = item_features(ds, emb)
        hist, target = training_examples(ds, hist_len)
        dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        cuda = dev.type == "cuda"  # GPU: fp16 autocast + loss scaling; CPU: plain fp32 (results not bit-identical)
        logq = torch.from_numpy(np.log(np.bincount(target, minlength=ds.n_vocab) / len(target) + 1e-12)).float().to(dev)
        feats_dev = {k: v.to(dev) for k, v in feats.items()}
        model = Towers(ds.n_vocab, len(ds.cat_names), emb.shape[1]).to(dev)
        opt = torch.optim.Adam(model.parameters(), lr=lr)
        scaler = torch.amp.GradScaler(dev.type, enabled=cuda)
        log, best = [], None
        for epoch in range(1, epochs + 1):
            model.train()
            perm = rng.permutation(len(target))
            for lo in range(0, len(perm), batch):
                sel = perm[lo : lo + batch]
                h = torch.from_numpy(hist[sel].astype(np.int64)).to(dev)
                t = torch.from_numpy(target[sel]).to(dev)
                with torch.autocast(dev.type, dtype=torch.float16, enabled=cuda):
                    logits = model.user_vec(feats_dev, h) @ model.item_vec(feats_dev, t).T / temp - logq[t][None, :]
                same = (t[:, None] == t[None, :]) & ~torch.eye(len(t), dtype=torch.bool, device=dev)
                labels = torch.arange(len(t), device=dev)
                loss = F.cross_entropy(logits.float().masked_fill(same, float("-inf")), labels)
                opt.zero_grad()
                scaler.scale(loss).backward()
                scaler.step(opt)
                scaler.update()
            if eval_fn:
                candidate = cls(copy.deepcopy(model).cpu(), feats, hist_len, ds.n_vocab)
                score = eval_fn(candidate)
                log.append({"epoch": epoch, "score": score})
                if best is None or score > best[0]:
                    best = (score, {k: v.detach().cpu().clone() for k, v in model.state_dict().items()})
        model.cpu()
        if cuda:
            del feats_dev
            torch.cuda.empty_cache()
        if best is not None:
            model.load_state_dict(best[1])
        return cls(model, feats, hist_len, ds.n_vocab), log

    def retrieve(self, q: Queries, n: int) -> tuple[np.ndarray, np.ndarray]:
        def scores(rows):
            with torch.no_grad():
                u = self.model.user_vec(self.feats, history_tensor([q.histories[i] for i in rows], self.hist_len))
            return u.numpy() @ self.item_vecs.T
        return retrieve_dense(q, n, self.n_rank, scores)

    def save(self, path) -> None:
        torch.save(self.model.state_dict(), path)

    @classmethod
    def load(cls, path, ds: Dataset, emb: np.ndarray, hist_len: int) -> "TwoTower":
        model = Towers(ds.n_vocab, len(ds.cat_names), emb.shape[1])
        model.load_state_dict(torch.load(path, weights_only=True))
        return cls(model, item_features(ds, emb), hist_len, ds.n_vocab)
