# Architecture

```mermaid
flowchart LR
  subgraph offline[Offline prep and training]
    D[download.py<br/>raw / 5-core + meta] --> B[build_dataset.py<br/>validate, dedupe, windows, core flags]
    B --> R[train_retrieval.py<br/>knn, mf, tt, emb on W0]
    R --> K[train_ranker.py<br/>labels W1, select W2]
    K --> P[eval_rerank.py<br/>policy on W2]
    P --> X[export_artifacts.py<br/>bundle + sha256 manifest]
  end
  subgraph serve[Serving: FastAPI /api/v1]
    X --> E[Engine<br/>verify bundle at startup]
    Q[request: persona / session / spec] --> E
    E --> S1[retrieve: knn, mf, tt, pop, sem] --> M[merge: quotas, round-robin, dedupe]
    M --> F[filter: seen, hidden, no title, hard constraints]
    F --> L[LightGBM lambdarank<br/>+ preference blend]
    L --> MMR[MMR re-rank<br/>caps, novelty, dedupe]
    MMR --> T[feed + trace]
    EV[POST /events] --> SS[(sessions + events<br/>Postgres)] --> E
    PR[POST /preferences/parse] --> G[Gemini: JSON schema only] --> V[strict validation] --> Q
  end
```

- **Time contract.** Windows W0..W3 split by timestamp quantiles. Prediction time t is a window start; every feature
  and history uses rows with ts < t. Serving uses t = W3 start (the bundle snapshot); session clicks join the
  history just before t.
- **One feature path.** `features/build.py::build_matrix` builds ranker rows for training, evaluation and serving.
- **Item indices.** Vocab items (W0, not cold) occupy [0, n_vocab); retrieval and evaluation rank vocab only.
- **Bundle.** `artifacts/{category}/bundles/{version}/` holds processed parquet, retrieval models, ranker, policy and
  the MiniLM encoder, with a sha256 manifest. Serving never touches dataset servers or training directories.
- **LLM boundary.** Gemini only turns text into a `PreferenceSpec`; the engine applies it as filters, a semantic
  query and score boosts. The LLM never retrieves or ranks.
