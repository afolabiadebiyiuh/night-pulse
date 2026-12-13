"""Forecast turnout for an event before it happens.

Model: Poisson regression. Turnout is a count, and the drivers multiply
(a headliner on a Saturday is a bigger boost than on a Thursday), which is
exactly what a Poisson model with a log link captures.
Split: train on events before TRAIN_END, test on events after (the "future").
"""
import json
import sqlite3

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import PoissonRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.config import DB_PATH, MODEL_DIR, START, TRAIN_END

CATEGORICAL = ["venue", "day_of_week", "promo_channel", "season"]
NUMERIC = ["log_spend", "headliner", "holiday", "rain", "weeks_since_start"]


def add_features(df):
    df = df.copy()
    month = pd.to_datetime(df["event_date"]).dt.month
    df["season"] = np.select([month.isin([1, 2]), month.isin([6, 7, 8])], ["Winter", "Summer"], "Peak")
    df["log_spend"] = np.log1p(df["promo_spend"] / 100)
    df["weeks_since_start"] = (pd.to_datetime(df["event_date"]) - pd.Timestamp(START)).dt.days / 7
    return df


def build_model():
    prep = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
        ("num", StandardScaler(), NUMERIC),
    ])
    return Pipeline([("prep", prep), ("reg", PoissonRegressor(alpha=1e-4, max_iter=1000))])


def predict(model, df):
    """Predicted turnout, capped at the venue's capacity."""
    return np.minimum(model.predict(add_features(df)[CATEGORICAL + NUMERIC]), df["capacity"]).round()


def main():
    with sqlite3.connect(DB_PATH) as con:
        events = pd.read_sql_query("SELECT * FROM event_summary", con)
        upcoming = pd.read_sql_query(
            "SELECT u.*, v.venue, v.capacity FROM upcoming_events u JOIN venues v USING (venue_id)", con)

    df = add_features(events)
    train = df[df["event_date"] < TRAIN_END]
    test = df[df["event_date"] >= TRAIN_END].copy()

    model = build_model().fit(train[CATEGORICAL + NUMERIC], train["turnout"])
    test["predicted"] = predict(model, test)

    # Baseline a promoter might use today: average turnout for that venue on that night.
    base = train.groupby(["venue", "day_of_week"])["turnout"].mean().rename("baseline")
    test = test.join(base, on=["venue", "day_of_week"])
    test["baseline"] = test["baseline"].fillna(train["turnout"].mean()).round()

    mae = mean_absolute_error(test["turnout"], test["predicted"])
    mae_base = mean_absolute_error(test["turnout"], test["baseline"])
    mape = float(np.mean(np.abs(test["turnout"] - test["predicted"]) / test["turnout"]))

    # Multipliers: exp(coefficient) = how much a factor scales expected turnout.
    names = model.named_steps["prep"].get_feature_names_out()
    coefs = model.named_steps["reg"].coef_
    effects = [{"feature": n.split("__")[-1], "multiplier": round(float(np.exp(c)), 3)}
               for n, c in zip(names, coefs) if n.startswith("cat__")]

    metrics = {
        "mae": round(float(mae), 1),
        "baseline_mae": round(float(mae_base), 1),
        "improvement_pct": round(100 * (1 - mae / mae_base), 1),
        "mape_pct": round(100 * mape, 1),
        "train_events": int(len(train)),
        "test_events": int(len(test)),
        "split": f"train before {TRAIN_END}, test on/after",
        "category_multipliers": effects,
        "headliner_multiplier": round(float(np.exp(coefs[list(names).index("num__headliner")]
                                                    / model.named_steps["prep"].named_transformers_["num"].scale_[1])), 2),
    }

    upcoming["predicted_turnout"] = predict(model, upcoming)
    upcoming["predicted_utilization"] = (upcoming["predicted_turnout"] / upcoming["capacity"]).round(3)
    upcoming["door_staff_needed"] = np.ceil(upcoming["predicted_turnout"] / 75).astype(int)  # 1 per 75 guests

    MODEL_DIR.mkdir(exist_ok=True)
    joblib.dump(model, MODEL_DIR / "turnout_model.joblib")
    (MODEL_DIR / "forecast_metrics.json").write_text(json.dumps(metrics, indent=2))
    with sqlite3.connect(DB_PATH) as con:
        test[["event_id", "event_date", "venue", "day_of_week", "promo_channel", "headliner",
              "turnout", "predicted", "baseline"]].to_sql("forecast_test", con, if_exists="replace", index=False)
        upcoming[["event_id", "event_date", "venue", "day_of_week", "promo_channel", "promo_spend",
                  "headliner", "holiday", "capacity", "predicted_turnout", "predicted_utilization",
                  "door_staff_needed"]].to_sql("forecast_upcoming", con, if_exists="replace", index=False)

    print(f"Forecast MAE {mae:.1f} guests vs baseline {mae_base:.1f} "
          f"({metrics['improvement_pct']}% better), MAPE {100 * mape:.1f}%")
    print(f"Forecast {len(upcoming)} upcoming events")


if __name__ == "__main__":
    main()
