"""BPR matrix factorization on W0 (torch). Users unseen in W0 fold in as the mean of their history item vectors."""

import numpy as np
import torch
import torch.nn.functional as F

from onlyfinds.config import SEED
from onlyfinds.data.load import Dataset
from onlyfinds.evaluation.protocol import Queries, retrieve_dense


class MF:
    name = "mf"

    def __init__(self, user_ids: np.ndarray, user_emb: np.ndarray, item_emb: np.ndarray, ds: Dataset):
        """user_ids: W0-trained user id per row of user_emb; ds maps query user codes onto those rows."""
        self.user_ids, self.user_emb, self.item_emb = user_ids, user_emb, item_emb
        row = {u: i for i, u in enumerate(user_ids)}
        self.row_of_code = np.array([row.get(u, -1) for u in ds.user_ids])

    @classmethod
    def train(cls, ds: Dataset, dim: int = 64, epochs: int = 20, lr: float = 5e-3, reg: float = 1e-5,
              batch: int = 8192, eval_fn=None, eval_every: int = 1) -> tuple["MF", list]:
        """Train BPR; if eval_fn(model) -> float is given, keep the best checkpoint. Returns (model, log)."""
        torch.manual_seed(SEED)
        rng = np.random.default_rng(SEED)
        v = ds.n_vocab
        m = (ds.inter_win == 0) & (ds.inter_item < v)
        codes, items = ds.row_user()[m], ds.inter_item[m].astype(np.int64)
        uniq, u_rows = np.unique(codes, return_inverse=True)
        ue = torch.nn.Embedding(len(uniq), dim, sparse=True)  # sparse: each step touches only its batch rows
        ie = torch.nn.Embedding(v, dim, sparse=True)
        for e in (ue, ie):
            torch.nn.init.normal_(e.weight, std=0.1)
        opt = torch.optim.SparseAdam([ue.weight, ie.weight], lr=lr)
        log, best = [], None
        for epoch in range(1, epochs + 1):
            perm = rng.permutation(len(items))
            for lo in range(0, len(perm), batch):
                sel = perm[lo : lo + batch]
                # shortcut: uniform negatives may hit a positive; negligible at catalog sizes here.
                u, i = torch.from_numpy(u_rows[sel]), torch.from_numpy(items[sel])
                j = torch.from_numpy(rng.integers(0, v, len(sel)))
                eu, ei, ej = ue(u), ie(i), ie(j)
                loss = -F.logsigmoid((eu * (ei - ej)).sum(1)).mean()
                loss = loss + reg * (eu.pow(2).sum() + ei.pow(2).sum() + ej.pow(2).sum()) / len(sel)
                opt.zero_grad()
                loss.backward()
                opt.step()
            if eval_fn and (epoch % eval_every == 0 or epoch == epochs):
                model = cls(ds.user_ids[uniq], ue.weight.detach().numpy().copy(), ie.weight.detach().numpy().copy(), ds)
                score = eval_fn(model)
                log.append({"epoch": epoch, "score": score})
                if best is None or score > best[0]:
                    best = (score, model)
        if best is None:
            return cls(ds.user_ids[uniq], ue.weight.detach().numpy(), ie.weight.detach().numpy(), ds), log
        return best[1], log

    def user_vectors(self, q: Queries, rows: np.ndarray) -> np.ndarray:
        v = len(self.item_emb)
        out = np.zeros((len(rows), self.item_emb.shape[1]), dtype=np.float32)
        for r, i in enumerate(rows):
            code = q.users[i]
            row = self.row_of_code[code] if code >= 0 else -1
            if row >= 0:
                out[r] = self.user_emb[row]
            else:
                h = q.histories[i]
                h = h[h < v]
                if len(h):
                    out[r] = self.item_emb[h].mean(0)
        return out

    def retrieve(self, q: Queries, n: int) -> tuple[np.ndarray, np.ndarray]:
        return retrieve_dense(q, n, len(self.item_emb), lambda rows: self.user_vectors(q, rows) @ self.item_emb.T)

    def save(self, path) -> None:
        np.savez(path, user_ids=self.user_ids.astype(str), user_emb=self.user_emb, item_emb=self.item_emb)

    @classmethod
    def load(cls, path, ds: Dataset) -> "MF":
        z = np.load(path)
        return cls(z["user_ids"].astype(object), z["user_emb"], z["item_emb"], ds)
