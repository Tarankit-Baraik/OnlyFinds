from scripts.eval_pref_blend import intent_hits, pick


def test_intent_hits_match_word_starts_only():
    titles = ["Sony WH-1000XM4 Headphones", "Wired earphones", "SSD 1TB", "Glassdoor"]
    assert intent_hits(titles, ["headphone", "ssd"]).tolist() == [True, False, True, False]


def test_pick_respects_loss_cap_and_prefers_smaller_weight_on_ties():
    sweep = [{"pref_blend_w": 0.0, "intent_match@20": 0.1, "ndcg_loss": 0.0},
             {"pref_blend_w": 0.6, "intent_match@20": 0.4, "ndcg_loss": 0.03},
             {"pref_blend_w": 1.0, "intent_match@20": 0.4, "ndcg_loss": 0.04},
             {"pref_blend_w": 2.0, "intent_match@20": 0.9, "ndcg_loss": 0.2}]
    assert pick(sweep)["pref_blend_w"] == 0.6
