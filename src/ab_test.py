"""A/B test: which promo post gets more RSVPs?

A = flyer-style graphic, B = 10-second crowd video from the last event.
Followers were randomly shown one version. Test: two-proportion z-test.
"""
import json
import sqlite3
from math import sqrt

from scipy.stats import norm

from src.config import DB_PATH, MODEL_DIR


def two_proportion_test(x_a, n_a, x_b, n_b, alpha=0.05):
    p_a, p_b = x_a / n_a, x_b / n_b
    pooled = (x_a + x_b) / (n_a + n_b)
    se = sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b))      # standard error under "no difference"
    z = (p_b - p_a) / se
    p_value = 2 * (1 - norm.cdf(abs(z)))
    se_diff = sqrt(p_a * (1 - p_a) / n_a + p_b * (1 - p_b) / n_b)
    margin = norm.ppf(1 - alpha / 2) * se_diff
    return {
        "n_a": n_a, "n_b": n_b,
        "rate_a": round(p_a, 4), "rate_b": round(p_b, 4),
        "abs_lift_pts": round(100 * (p_b - p_a), 2),
        "rel_lift_pct": round(100 * (p_b - p_a) / p_a, 1),
        "ci_95_pts": [round(100 * (p_b - p_a - margin), 2), round(100 * (p_b - p_a + margin), 2)],
        "z": round(z, 2),
        "p_value": round(p_value, 4),
        "significant": bool(p_value < alpha),
    }


def main():
    with sqlite3.connect(DB_PATH) as con:
        rows = dict((v, (n, x)) for v, n, x in con.execute(
            "SELECT variant, COUNT(*), SUM(rsvped) FROM ab_test GROUP BY variant"))
    (n_a, x_a), (n_b, x_b) = rows["A"], rows["B"]
    result = two_proportion_test(x_a, n_a, x_b, n_b)
    MODEL_DIR.mkdir(exist_ok=True)
    (MODEL_DIR / "ab_result.json").write_text(json.dumps(result, indent=2))
    print(f"RSVP rate A {result['rate_a']:.2%} vs B {result['rate_b']:.2%}: "
          f"B lifted RSVPs {result['rel_lift_pct']}% (p = {result['p_value']})")


if __name__ == "__main__":
    main()
