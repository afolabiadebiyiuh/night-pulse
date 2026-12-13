-- name: headline
SELECT COUNT(*)                         AS events,
       SUM(turnout)                     AS checkins,
       ROUND(AVG(turnout), 0)           AS avg_turnout,
       ROUND(100.0 * AVG(utilization), 1) AS avg_utilization_pct,
       (SELECT COUNT(DISTINCT guest_id) FROM checkins) AS unique_guests
FROM event_summary;

-- name: repeat_guests
-- Share of guests who came back at least once, and share of check-ins made by repeat guests.
WITH visits AS (
    SELECT guest_id, COUNT(*) AS n FROM checkins GROUP BY guest_id
)
SELECT ROUND(100.0 * SUM(CASE WHEN n > 1 THEN 1 ELSE 0 END) / COUNT(*), 1) AS repeat_guest_rate_pct,
       ROUND(100.0 * SUM(CASE WHEN n > 1 THEN n ELSE 0 END) / SUM(n), 1)    AS checkins_from_repeats_pct,
       ROUND(AVG(n), 2)                                                     AS avg_visits_per_guest
FROM visits;

-- name: new_vs_returning
-- Each month: how many check-ins were a guest's first visit vs a return visit.
WITH numbered AS (
    SELECT event_date,
           ROW_NUMBER() OVER (PARTITION BY guest_id ORDER BY event_date, checkin_id) AS visit_no
    FROM checkin_detail
)
SELECT substr(event_date, 1, 7)                                     AS month,
       SUM(CASE WHEN visit_no = 1 THEN 1 ELSE 0 END)                 AS first_visits,
       SUM(CASE WHEN visit_no > 1 THEN 1 ELSE 0 END)                 AS return_visits,
       ROUND(100.0 * AVG(CASE WHEN visit_no > 1 THEN 1.0 ELSE 0 END), 1) AS returning_pct
FROM numbered
GROUP BY month
ORDER BY month;

-- name: turnout_by_night
SELECT day_of_week,
       COUNT(*)                AS events,
       ROUND(AVG(turnout), 0)  AS avg_turnout
FROM event_summary
GROUP BY day_of_week
ORDER BY CASE day_of_week WHEN 'Thursday' THEN 1 WHEN 'Friday' THEN 2
                          WHEN 'Saturday' THEN 3 ELSE 4 END;

-- name: turnout_by_venue
SELECT venue,
       neighborhood,
       capacity,
       COUNT(*)                             AS events,
       ROUND(AVG(turnout), 0)               AS avg_turnout,
       ROUND(100.0 * AVG(utilization), 1)   AS avg_utilization_pct,
       SUM(CASE WHEN utilization >= 0.95 THEN 1 ELSE 0 END) AS sellout_nights
FROM event_summary
GROUP BY venue
ORDER BY avg_turnout DESC;

-- name: turnout_by_channel
-- Average turnout by the night's main promo channel, and how many guests said they heard via each channel.
WITH by_event AS (
    SELECT promo_channel, ROUND(AVG(turnout), 0) AS avg_turnout, COUNT(*) AS events
    FROM event_summary GROUP BY promo_channel
),
heard AS (
    SELECT heard_via AS promo_channel, COUNT(*) AS guests_heard_via
    FROM checkins GROUP BY heard_via
)
SELECT h.promo_channel, b.events, b.avg_turnout, h.guests_heard_via
FROM heard h
LEFT JOIN by_event b ON b.promo_channel = h.promo_channel
ORDER BY h.guests_heard_via DESC;

-- name: arrivals_by_hour
SELECT hours_after_9pm,
       CASE WHEN arrival_hour = 0 THEN '12 AM'
            WHEN arrival_hour < 12 THEN arrival_hour || ' AM'
            ELSE (arrival_hour - 12) || ' PM' END AS hour_label,
       COUNT(*)                                    AS checkins,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_checkins
FROM checkin_detail
GROUP BY hours_after_9pm, hour_label
ORDER BY hours_after_9pm;

-- name: monthly_turnout
SELECT substr(event_date, 1, 7)  AS month,
       COUNT(*)                  AS events,
       SUM(turnout)              AS checkins,
       ROUND(AVG(turnout), 0)    AS avg_turnout
FROM event_summary
GROUP BY month
ORDER BY month;
