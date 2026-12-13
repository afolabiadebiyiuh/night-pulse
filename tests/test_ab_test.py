from src.ab_test import two_proportion_test


def test_matches_hand_calculation():
    # 400/10,000 vs 460/10,000: pooled p = 0.043, z is about 2.09, p is about 0.04
    r = two_proportion_test(400, 10_000, 460, 10_000)
    assert abs(r["z"] - 2.09) < 0.01
    assert 0.03 < r["p_value"] < 0.045
    assert r["significant"]
    assert r["ci_95_pts"][0] > 0


def test_no_difference_is_not_significant():
    r = two_proportion_test(500, 10_000, 500, 10_000)
    assert r["z"] == 0
    assert not r["significant"]
