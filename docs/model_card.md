# Model card

All metrics live in [RESULTS.md](../RESULTS.md) and `reports/{category}/`; this card describes the models only.

## Retrieval (trained on W0)
- **Item-kNN**: cosine over a user-length-weighted (1/log(1+n)) W0 user-item matrix, top-100 neighbours per item;
  user score = recency-weighted (0.9^j) sum over the last 20 vocab history items.
- **BPR-MF**: 64-d user/item embeddings (torch, SparseAdam), uniform negatives; epochs chosen by W2 Recall@300.
  Users unseen in W0 use the mean of their history item vectors.
- **Two-tower**: item tower = ID 64 + category 16 + price bucket 8 + MiniLM text -> 64, MLP -> 64, L2-normalized;
  user tower = mean of the last 20 history items' tower inputs -> MLP -> 64. In-batch softmax with logQ correction,
  temperature 0.05, batch 1024, <= 10 epochs selected on W2.
- **Popularity**: time-decayed (90-day half-life) popularity weighted by the user's category shares, as of t.
- **Semantic**: cosine between MiniLM item embeddings and the mean of recent history embeddings, or a preference text.
- Per-category quotas come from the P3 gate (sources that do not beat popularity at Recall@300 get quota 0; their
  scores still feed the ranker).

## Ranker
LightGBM lambdarank (63 leaves, lr 0.05, min_data 50, feature_fraction 0.8, <= 500 trees, early stop on W2
NDCG@20), trained on <= 30k W1 queries; logistic regression and LightGBM binary are compared. Features: user,
item (as-of), retrieval ranks/scores, text and co-occurrence similarity, category/price/brand match. No preference
features (no historical intent labels).

## Re-ranking
Greedy MMR with relevance normalization, category cap, brand cap, bounded novelty boost (<= 0.05) and
near-duplicate removal (cosine > 0.95). Lambda and category cap chosen on W2 by a pre-set rule: maximum ILD@20 with
<= 5% relative NDCG@20 loss. Caps relax only if they would leave the feed short (traced).

## Preference parser
Gemini (model from `GEMINI_MODEL`) fills a JSON schema; replies are validated strictly; statuses cover every failure.
A regex/lexicon rule parser is the baseline. Labels in `tests/evaluation/pref_set.jsonl` are reviewed by the user (2026-12-05).

## Intended use and limits
Research/portfolio demonstration of offline recommender evaluation. Not tested online; replay metrics only credit
logged interactions; reviews are a proxy for purchases; the Electronics population is 5-core filtered.
