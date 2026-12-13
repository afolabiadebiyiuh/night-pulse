# Night Pulse: Crowd Analytics for Event Promoters

**How many people will show up, when will they arrive, and which promo actually works?**

Night Pulse is an analytics tool for nightlife promoters and venues. It turns door check-ins into the numbers a promoter needs to plan a night: turnout by night and venue, peak arrival time, repeat guests, a **turnout forecast** for upcoming events, and an **A/B test** of two promo posts.

> All data is simulated: 1,109 events at 5 fictional Houston venues and 238,351 check-ins, January 2025 to November 2026. No real venue or guest data is used.

![Crowd overview](docs/overview.png)

## Results (simulated data)

| Question | Answer |
|---|---|
| When do people arrive? | Peak at **11 PM** (43% of check-ins); 75% arrive between 11 PM and 1 AM |
| Do guests come back? | **38%** of guests returned at least once, and they make up 84% of all check-ins |
| How accurate is the forecast? | Off by **±37 guests** on average, **24% better** than the usual rule of thumb (average for that venue and night) |
| Which promo post wins? | The crowd video beat the flyer: RSVPs **7.9% → 9.5%** (+21% relative, p = 0.002) |

## What it does

1. **Simulate** events and check-ins (`src/generate_data.py`): turnout depends on venue, night, promo channel and spend, headliners, holidays, rain and season. Guests come from a pool of about 40,000 people who go out at different rates, so there are real regulars.
2. **Load and check** (`src/load.py`): SQLite tables plus integrity checks (no check-ins for unknown events, no guest checked in twice at one event, no event over capacity).
3. **Analyze in SQL** (`sql/kpis.sql`): turnout by night, venue and channel; arrivals by hour; repeat-guest rate; new vs returning guests by month (`ROW_NUMBER()` window function).
4. **Forecast turnout** (`src/forecast.py`): Poisson regression, trained on events before June 2026 and tested on the events after.
5. **A/B test** (`src/ab_test.py`): two-proportion z-test with a 95% confidence interval.
6. **Dashboard** (`app.py`): Streamlit app with a "Plan a night" tool. Pick a venue, night, channel, spend and headliner, and get expected turnout, % of capacity and door staff needed.
7. **Tableau** (`src/export_tableau.py`): exports clean CSVs for a Tableau dashboard (see `tableau/README.md`).

## Why these methods

- **Poisson regression for turnout.** Turnout is a count, and its drivers multiply: a headliner adds more people on a Saturday than on a Thursday. A Poisson model with a log link captures that, and each factor reads as a multiplier (a headliner is about ×1.3).
- **Time-based test.** The forecast is graded only on events that happened after the training data, the way it would be used for real.
- **A baseline to beat.** Promoters already guess "same as a usual Saturday here." The model has to beat that, and it does by 24%.
- **A/B test discipline.** Random assignment, one metric chosen up front (RSVP rate), sample size fixed before looking, and a confidence interval, not just a p-value.

## Run it (Mac)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m src.pipeline      # generate -> load + check -> forecast -> A/B test -> Tableau export (about 5 seconds)
streamlit run app.py        # opens in your browser
pytest                      # checks the A/B test math against a hand calculation
```

## Project layout

```
app.py                  Streamlit dashboard (3 pages)
src/generate_data.py    simulated venues, events, check-ins, A/B test, upcoming events
src/load.py             load into SQLite + integrity checks
src/forecast.py         Poisson turnout forecast, baseline comparison, upcoming-event forecasts
src/ab_test.py          two-proportion z-test
src/export_tableau.py   CSVs for Tableau
sql/views.sql           event_summary and checkin_detail views
sql/kpis.sql            named analysis queries
tableau/README.md       how to build the Tableau dashboard
```

![Forecast](docs/forecast.png)

## Next steps

- Build the Tableau Public version of the dashboard and link it here.
- Add weather forecasts as an input for upcoming nights.
- Measure each channel's cost per guest (promo spend ÷ guests who heard via that channel).

Built by Afolabi Adebiyi · Python, SQL (SQLite), pandas, scikit-learn, SciPy, Streamlit, Tableau
