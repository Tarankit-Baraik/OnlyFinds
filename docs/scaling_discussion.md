# Scaling discussion (design reasoning only)

What changes if catalog, users or traffic grow by 10-100x. Nothing here is measured.

- **Retrieval.** Exact matmul over the vocab is fine at 10^4-10^5 items. Past ~10^6, move two-tower and semantic
  scoring to an ANN index (HNSW/IVF-PQ) with periodic rebuilds; keep exact scoring for re-ranking candidates.
  Item-kNN neighbour lists already bound per-request work to history length x 100.
- **Concurrency.** Per-request numpy/BLAS calls oversubscribe cores under concurrent load; cap BLAS threads per
  worker and scale out with more processes behind a load balancer. Precompute per-snapshot item vectors and
  popularity (already cached per t).
- **Freshness.** Retrieval is frozen at W0 and history-conditioned, so new interactions need no retraining; new
  items enter through the semantic source until the next retrain. Retrain on a schedule; ship bundles atomically
  via the LATEST pointer and manifest checks.
- **Features.** As-of stats are recomputed per snapshot from raw interactions; at scale, materialize them in a
  feature store with point-in-time joins to keep train/serve parity.
- **Ranker.** LightGBM inference over ~500 candidates is cheap; the cost driver is candidate count, so tune quotas
  before adding trees. Larger training sets need out-of-core datasets or sampling of negatives per query.
- **Sessions/events.** Postgres with an index on session_id handles moderate write rates; beyond that, append events
  to a log/stream and keep hot session state in a cache.
- **LLM parsing.** Cache hit rate decides cost; normalize text, cache by schema/model/prompt version, and degrade to
  `disabled`/rule parsing when quota runs out. Keep the LLM out of the per-item ranking loop.
- **Evaluation.** Bootstrap and full-catalog ranking are chunked; for 10^6 users, sample evaluation users with a
  fixed seed and report the sample size.
