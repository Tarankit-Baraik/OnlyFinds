# Leakage audit

| Trap | Control | Test |
|---|---|---|
| Meta aggregates (average_rating, rating_number, bought_together) are a later snapshot | Not read: `build_dataset.META_COLS` | `tests/unit/test_dataset.py::test_leaky_columns_dropped` |
| Helpful votes accrue after the review | Not read: `REVIEW_COLS` | `test_leaky_columns_dropped` |
| Target interaction's own fields used as features | Features use only rows with ts < t; `check_past` raises on future rows | `tests/unit/test_features.py::test_features_raise_on_future_data` |
| As-of item stats see the future | `snapshot(ds, t)` keeps ts < t only | `test_features.py::test_future_rows_never_change_item_stats` |
| Retrieval trained on label windows | Retrieval fits on W0 only; ranker labels from W1; selection on W2 | `tests/unit/test_retrieval.py`, `pipelines/train_*` (window args) |
| Test window reused for tuning | W3 needs `allow_test`; `claim_test_run` refuses a second run per config hash | `tests/evaluation/test_protocol.py::test_w3_requires_guard`, `::test_test_run_guard` |
| Core filter computed on all windows | `add_core_flags` counts W0 (items) and W0+W1 (users) | `test_dataset.py::test_core_flags_use_train_windows_only` |
| Same (user, item) in two windows | Earliest interaction kept | `test_dataset.py::test_no_pair_in_two_windows` |
| Windows overlap at cutoffs | ts == cutoff goes to the later window | `test_dataset.py::test_windows_strictly_ordered` |
| Scaler/imputer fit on validation | Logistic pipeline is fit on W1 training rows only | (by construction in `ranking/ranker.py`) |
| Vocab fit beyond train | Vocab = W0 items with >= min_item_w0 W0 rows | `tests/evaluation/test_protocol.py::test_catalog_vocab_first` |
| Train/serve feature skew | One `build_matrix`; single-user rows equal batch rows | `test_features.py::test_build_matrix_shape_and_train_serve_parity` |
| Recommending history items | Retrieval masks history; `evaluate` rejects any leak | `test_protocol.py::test_history_leak_rejected` |

**Known, documented exception.** Electronics uses the UCSD 5-core benchmark: its >= 5-ratings filter was computed over
the full timeline, so population selection uses future activity. Video_Games uses raw reviews without that filter.
