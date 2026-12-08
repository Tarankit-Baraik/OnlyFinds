import json

from onlyfinds.api.app import evaluation_summary


def metric(mean):
    return {"mean": mean, "ci95": [mean / 2, mean * 2]}


def test_summary_rows_and_optional_reports(tmp_path):
    (tmp_path / "ranker_W3.json").write_text(json.dumps({
        "name": "ranker", "window": "W3", "n_users": 7,
        "metrics": {"ndcg@20": metric(0.04), "recall@20": metric(0.1)},
        "beyond_accuracy": {"coverage@20": 0.1, "novelty@20": 10.0, "ild@20": 0.6}}))
    (tmp_path / "pop_W2.json").write_text(json.dumps({  # older report without beyond-accuracy metrics
        "name": "pop", "window": "W2", "n_users": 9,
        "metrics": {"ndcg@20": {"mean": 0.01}, "recall@20": {"mean": 0.02}}}))
    (tmp_path / "ranker_W1.json").write_text("{}")  # not a W2/W3 report: ignored
    s = evaluation_summary(tmp_path)
    assert [r["name"] for r in s["reports"]] == ["pop", "ranker"]
    pop, ranker = s["reports"]
    assert ranker["ndcg20_ci"] == [0.02, 0.08] and ranker["ild20"] == 0.6 and ranker["n_users"] == 7
    assert pop["ndcg20_ci"] is None and pop["coverage20"] is None
    assert s["retrieval"] is s["latency"] is s["test_runs"] is s["simulation"] is None

    (tmp_path / "retrieval_W2.json").write_text(json.dumps({
        "window": "W2", "n_users": 9, "N_candidates": 500, "quotas": {"tt": 500}, "gate": {"x": 1},
        "recall": {"tt": {"recall@100": metric(0.1), "recall@300": metric(0.2)}}}))
    (tmp_path / "latency.json").write_text(json.dumps({"budget_feed_p95_ms": 150}))
    ret = evaluation_summary(tmp_path)["retrieval"]
    assert ret == {"window": "W2", "n_users": 9, "N_candidates": 500, "quotas": {"tt": 500},
                   "recall": {"tt": {"recall@100": 0.1, "recall@300": 0.2}}}
    assert evaluation_summary(tmp_path)["latency"] == {"budget_feed_p95_ms": 150}
