"""Night Pulse dashboard. Run with: streamlit run app.py"""
import json

import altair as alt
import joblib
import pandas as pd
import streamlit as st

from src.config import AS_OF, DB_PATH, MODEL_DIR
from src.db import query
from src.forecast import predict

st.set_page_config(page_title="Night Pulse", page_icon="🌙", layout="wide")

if not DB_PATH.exists():
    # First run (e.g. on Streamlit Community Cloud): build the data and models once.
    from src import generate_data, load, forecast, ab_test
    with st.spinner("First run: generating data and training the model (about 15 seconds)..."):
        for step in (generate_data, load, forecast, ab_test):
            step.main()

st.sidebar.title("Night Pulse")
st.sidebar.caption(f"Crowd analytics for event promoters · simulated data through {AS_OF}")
page = st.sidebar.radio("Page", ["Crowd overview", "Turnout forecast", "Promo A/B test"])


def bar(df, x, y, x_title=None, y_title=None, sort=None, horizontal=False):
    enc = dict(x=alt.X(f"{x}:Q", title=x_title), y=alt.Y(f"{y}:N", sort=sort or "-x", title=y_title)) \
        if horizontal else dict(x=alt.X(f"{x}:N", sort=sort, title=x_title, axis=alt.Axis(labelAngle=0)), y=alt.Y(f"{y}:Q", title=y_title))
    return alt.Chart(df).mark_bar().encode(**enc, tooltip=list(df.columns))


if page == "Crowd overview":
    st.title("Crowd overview")
    h = query("headline").iloc[0]
    r = query("repeat_guests").iloc[0]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Events", f"{int(h.events):,}")
    c2.metric("Check-ins", f"{int(h.checkins):,}")
    c3.metric("Avg capacity filled", f"{h.avg_utilization_pct}%")
    c4.metric("Repeat-guest rate", f"{r.repeat_guest_rate_pct}%",
              help="Share of guests who came back at least once")

    left, right = st.columns(2)
    with left:
        st.subheader("When do people arrive?")
        arr = query("arrivals_by_hour")
        st.altair_chart(bar(arr, "hour_label", "pct_of_checkins", None, "% of check-ins",
                            sort=list(arr["hour_label"])), width="stretch")
        peak = arr.loc[arr["checkins"].idxmax()]
        st.caption(f"Peak hour: {peak.hour_label} ({peak.pct_of_checkins}% of check-ins). "
                   "Staff the door and bar for that window.")
    with right:
        st.subheader("Average turnout by night")
        st.altair_chart(bar(query("turnout_by_night"), "day_of_week", "avg_turnout", None, "Avg turnout",
                            sort=["Thursday", "Friday", "Saturday", "Sunday"]), width="stretch")
        st.caption("Sunday = holiday-weekend Sundays only.")

    st.subheader("Venues")
    st.dataframe(query("turnout_by_venue"), hide_index=True, width="stretch",
                 column_config={"sellout_nights": st.column_config.NumberColumn(
                     "Sell-out nights", help="Nights at 95%+ of capacity")})

    left, right = st.columns(2)
    with left:
        st.subheader("How guests heard about the night")
        ch = query("turnout_by_channel")
        st.altair_chart(bar(ch, "guests_heard_via", "promo_channel", "Guests", None, horizontal=True),
                        width="stretch")
    with right:
        st.subheader("Returning guests by month")
        nv = query("new_vs_returning")
        st.line_chart(nv, x="month", y="returning_pct", y_label="% of check-ins from returning guests")

elif page == "Turnout forecast":
    st.title("Turnout forecast")
    m = json.loads((MODEL_DIR / "forecast_metrics.json").read_text())
    c1, c2, c3 = st.columns(3)
    c1.metric("Average error (MAE)", f"±{m['mae']:.0f} guests",
              f"{m['improvement_pct']}% better than the baseline")
    c2.metric("Baseline error", f"±{m['baseline_mae']:.0f} guests",
              help="Baseline: average turnout for that venue on that night of the week")
    c3.metric("Average % error (MAPE)", f"{m['mape_pct']}%")
    st.caption(f"Poisson regression · trained on {m['train_events']} events, tested on the "
               f"{m['test_events']} events that came after ({m['split']}).")

    st.subheader("Plan a night")
    model = joblib.load(MODEL_DIR / "turnout_model.joblib")
    venues = query("SELECT venue, venue_id, capacity FROM venues")
    a, b, c = st.columns(3)
    venue = a.selectbox("Venue", venues["venue"])
    day = a.selectbox("Night", ["Thursday", "Friday", "Saturday"], index=2)
    channel = b.selectbox("Main promo channel", ["Instagram", "TikTok", "Promoter text list", "Flyers"])
    spend = b.select_slider("Promo spend ($)", [0, 100, 250, 500, 1000], value=250)
    date = c.date_input("Date", pd.Timestamp(AS_OF) + pd.Timedelta(days=13))
    headliner = c.toggle("Headliner booked")
    holiday = c.toggle("Holiday weekend")
    cap = int(venues.set_index("venue").loc[venue, "capacity"])
    plan = pd.DataFrame([{"venue": venue, "day_of_week": day, "promo_channel": channel,
                          "promo_spend": spend, "headliner": int(headliner), "holiday": int(holiday),
                          "rain": 0, "event_date": str(date), "capacity": cap}])
    pred = int(predict(model, plan)[0])
    k1, k2, k3 = st.columns(3)
    k1.metric("Expected turnout", f"{pred} guests", help=f"Typical error: ±{m['mae']:.0f} guests")
    k2.metric(f"Capacity filled (of {cap})", f"{pred / cap:.0%}")
    k3.metric("Door staff needed", -(-pred // 75), help="1 per 75 guests")

    st.subheader("Next 5 weeks")
    up = query("SELECT * FROM forecast_upcoming ORDER BY event_date")
    st.dataframe(up, hide_index=True, width="stretch", column_config={
        "predicted_utilization": st.column_config.ProgressColumn("Capacity filled", format="percent",
                                                                 min_value=0, max_value=1)})

    st.subheader("Forecast vs actual (test period)")
    ft = query("SELECT * FROM forecast_test")
    pts = alt.Chart(ft).mark_circle(opacity=0.5).encode(
        x=alt.X("predicted:Q", title="Predicted turnout"), y=alt.Y("turnout:Q", title="Actual turnout"),
        color="venue:N", tooltip=["event_date", "venue", "day_of_week", "turnout", "predicted"])
    line = alt.Chart(pd.DataFrame({"v": [0, ft[["turnout", "predicted"]].max().max()]})).mark_line(
        strokeDash=[4, 4], color="gray").encode(x="v:Q", y="v:Q")
    st.altair_chart(pts + line, width="stretch")
    st.caption("Points on the dashed line were forecast exactly. Capacity caps the biggest nights.")

else:
    st.title("Promo A/B test")
    r = json.loads((MODEL_DIR / "ab_result.json").read_text())
    st.write("**Question:** which promo post gets more RSVPs?  \n"
             "**A:** flyer-style graphic · **B:** 10-second crowd video from the last event.  \n"
             f"Followers were randomly shown one version ({r['n_a']:,} saw A, {r['n_b']:,} saw B).")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("RSVP rate A", f"{r['rate_a']:.2%}")
    c2.metric("RSVP rate B", f"{r['rate_b']:.2%}", f"{r['rel_lift_pct']:+}% relative")
    c3.metric("p-value", r["p_value"], "significant" if r["significant"] else "not significant",
              delta_color="normal" if r["significant"] else "off")
    c4.metric("95% CI of the lift (pts)", f"+{r['ci_95_pts'][0]:.1f} to +{r['ci_95_pts'][1]:.1f}",
              help="Percentage points added to the RSVP rate by version B")
    df = pd.DataFrame({"version": ["A: flyer", "B: crowd video"], "rsvp_rate": [r["rate_a"], r["rate_b"]]})
    st.altair_chart(alt.Chart(df).mark_bar(size=60).encode(
        x=alt.X("version:N", title=None, axis=alt.Axis(labelAngle=0)), y=alt.Y("rsvp_rate:Q", title="RSVP rate", axis=alt.Axis(format="%"))),
        width="stretch")
    verdict = ("**Decision: ship version B.** The lift is statistically significant and the whole "
               "confidence interval is above zero." if r["significant"] else
               "**Decision: no clear winner.** Keep testing or pick on cost.")
    st.markdown(verdict)
    st.caption(f"Two-proportion z-test, z = {r['z']}. Checked before the test: random assignment, one "
               "metric chosen up front (RSVP rate), and a sample size fixed in advance (no peeking).")
