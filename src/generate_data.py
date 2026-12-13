"""Simulate nightlife events: venues, nights, door check-ins, and a promo A/B test.

Turnout depends on things a promoter controls or can see coming: venue, night of
the week, promo channel and spend, whether there is a headliner, holidays, rain
and season. A pool of regulars makes repeat-guest analysis possible.
"""
import numpy as np
import pandas as pd

from src.config import AS_OF, DATA_DIR, SEED, START

VENUES = pd.DataFrame({
    "venue_id": ["V1", "V2", "V3", "V4", "V5"],
    "venue": ["Velvet Room", "Skyline Lounge", "Bayou Social", "The Warehouse", "Eastside Hall"],
    "neighborhood": ["Midtown", "Downtown", "Montrose", "EaDo", "East End"],
    "capacity": [250, 180, 300, 600, 400],
    "base_crowd": [150, 110, 170, 300, 210],
})
CHANNELS = {"Instagram": 1.10, "TikTok": 1.15, "Promoter text list": 1.00, "Flyers": 0.85}
DOW_EFFECT = {"Thursday": 0.70, "Friday": 1.00, "Saturday": 1.20, "Sunday": 0.75}
HOLIDAY_SUNDAYS = ["2025-05-25", "2025-08-31", "2026-05-24", "2026-09-06"]  # long weekends
HOLIDAY_NIGHTS = set(HOLIDAY_SUNDAYS + ["2025-12-31", "2026-12-31", "2025-07-04", "2026-07-03",
                                        "2025-11-26", "2026-11-25"])


def make_events(rng, end):
    rows, n = [], 0
    for night in pd.date_range(START, end):
        day = night.day_name()
        if day not in ("Thursday", "Friday", "Saturday") and night.strftime("%Y-%m-%d") not in HOLIDAY_NIGHTS:
            continue
        for _, v in VENUES.iterrows():
            if day == "Thursday" and v.venue_id in ("V4", "V5"):
                continue                      # big rooms don't open on Thursdays
            if rng.random() < 0.15:
                continue                      # some nights are dark (private events, etc.)
            n += 1
            rows.append({
                "event_id": f"E{n:05d}",
                "venue_id": v.venue_id,
                "event_date": night.strftime("%Y-%m-%d"),
                "day_of_week": day if day in DOW_EFFECT else "Sunday",
                "promo_channel": rng.choice(list(CHANNELS), p=[.35, .25, .25, .15]),
                "promo_spend": int(rng.choice([0, 100, 250, 500, 1000], p=[.15, .25, .3, .2, .1])),
                "headliner": int(rng.random() < 0.18),
                "holiday": int(night.strftime("%Y-%m-%d") in HOLIDAY_NIGHTS),
                "rain": int(rng.random() < (0.22 if night.month in (5, 6, 9, 10) else 0.12)),
            })
    return pd.DataFrame(rows)


def expected_turnout(events):
    v = events.merge(VENUES, on="venue_id")
    month = pd.to_datetime(v["event_date"]).dt.month
    season = np.where(month.isin([1, 2]), 0.85, np.where(month.isin([6, 7, 8]), 0.95, 1.0))
    growth = 1 + 0.15 * (pd.to_datetime(v["event_date"]) - pd.Timestamp(START)).dt.days / 700
    mu = (v["base_crowd"]
          * v["day_of_week"].map(DOW_EFFECT)
          * v["promo_channel"].map(CHANNELS)
          * (1 + 0.09 * np.log1p(v["promo_spend"] / 100))
          * np.where(v["headliner"] == 1, 1.45, 1.0)
          * np.where(v["holiday"] == 1, 1.30, 1.0)
          * np.where(v["rain"] == 1, 0.78, 1.0)
          * season * growth)
    return mu.to_numpy(), v["capacity"].to_numpy()


def make_checkins(events, rng):
    mu, cap = expected_turnout(events)
    turnout = np.minimum(rng.negative_binomial(20, 20 / (20 + mu)), cap)
    # Guests: a scene of ~40,000 people who go out at different rates (a few go
    # almost every weekend, most go now and then), plus some first-timers each night.
    pool = 40_000
    weight = rng.lognormal(0, 1.3, pool)
    pool_p = weight / weight.sum()
    channels = list(CHANNELS)
    rows, new_id = [], pool
    for (eid, ch), n in zip(events[["event_id", "promo_channel"]].itertuples(index=False), turnout):
        n_new = rng.binomial(n, 0.12)                        # brand-new to the scene
        guests = list(np.unique(rng.choice(pool, n - n_new, p=pool_p)))
        n_new = n - len(guests)                              # top up any duplicates with new guests
        guests += list(range(new_id, new_id + n_new))
        new_id += n_new
        # Arrival: most between 10:30 PM and 12:30 AM (minutes after 9 PM).
        arrive = np.clip(rng.normal(165, 50, len(guests)), 0, 330).astype(int)
        heard = rng.choice(channels + ["Word of mouth"], len(guests), p=[.18, .14, .14, .08, .46])
        heard = np.where(rng.random(len(guests)) < 0.35, ch, heard)   # the night's channel gets extra credit
        for g, a, h in zip(guests, arrive, heard):
            rows.append((eid, f"G{g:06d}", f"{21 + a // 60:02d}:{a % 60:02d}" if a < 180
                         else f"{(a // 60 - 3):02d}:{a % 60:02d}", h))
    df = pd.DataFrame(rows, columns=["event_id", "guest_id", "arrival_time", "heard_via"])
    df.insert(0, "checkin_id", [f"CK{i:07d}" for i in range(1, len(df) + 1)])
    return df


def make_ab_test(rng):
    """Two versions of the same promo post, shown at random to followers (Oct-Nov 2026).
    A = flyer-style graphic; B = 10-second crowd video from the last event."""
    n = 12_000
    variant = rng.choice(["A", "B"], n)
    p = np.where(variant == "A", 0.080, 0.094)
    return pd.DataFrame({
        "user_id": [f"U{i:06d}" for i in range(n)],
        "variant": variant,
        "rsvped": (rng.random(n) < p).astype(int),
    })


def make_upcoming(rng):
    """Planned events after AS_OF with no check-ins yet: these get forecast."""
    nights = pd.date_range(pd.Timestamp(AS_OF) + pd.Timedelta(days=1), periods=35)
    ev = make_events(rng, nights[-1])
    ev = ev[pd.to_datetime(ev["event_date"]) > pd.Timestamp(AS_OF)].copy()
    ev["rain"] = 0                                   # unknown ahead of time; assume dry
    ev["event_id"] = [f"F{i:04d}" for i in range(1, len(ev) + 1)]
    return ev


def main():
    rng = np.random.default_rng(SEED)
    DATA_DIR.mkdir(exist_ok=True)
    events = make_events(rng, AS_OF)
    checkins = make_checkins(events, rng)
    VENUES.drop(columns="base_crowd").to_csv(DATA_DIR / "venues.csv", index=False)
    events.to_csv(DATA_DIR / "events.csv", index=False)
    checkins.to_csv(DATA_DIR / "checkins.csv", index=False)
    make_ab_test(rng).to_csv(DATA_DIR / "ab_test.csv", index=False)
    make_upcoming(rng).to_csv(DATA_DIR / "upcoming_events.csv", index=False)
    print(f"Wrote {len(events)} events and {len(checkins):,} check-ins to {DATA_DIR}")


if __name__ == "__main__":
    main()
