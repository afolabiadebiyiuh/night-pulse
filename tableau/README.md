# Tableau dashboard

`python -m src.pipeline` writes three CSVs here:

| File | One row per | Use it for |
|---|---|---|
| `events.csv` | event | turnout, capacity filled, venue, night, channel, spend, headliner |
| `checkins.csv` | guest check-in | arrival times (`hours_after_9pm`), repeat guests, how guests heard |
| `forecast_upcoming.csv` | upcoming event | forecast turnout and door staff for the next 5 weeks |

## Suggested dashboard (Tableau Public, free)

1. **KPI tiles:** events, check-ins, average capacity filled, repeat-guest rate.
2. **Arrivals by hour:** bar chart of `checkins.csv`, `hours_after_9pm` on columns, COUNT on rows.
3. **Turnout by night and venue:** heat map of `events.csv`, `day_of_week` × `venue`, AVG(`turnout`).
4. **Turnout over time:** line chart of SUM(`turnout`) by month.
5. **Next 5 weeks:** table of `forecast_upcoming.csv`, colored by `predicted_utilization`.
6. Add filters for venue and night, and apply them to all sheets.

Publish it to Tableau Public and paste the link into the main README.
