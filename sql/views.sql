-- One row per event with its turnout.
DROP VIEW IF EXISTS event_summary;
CREATE VIEW event_summary AS
SELECT e.*,
       v.venue,
       v.neighborhood,
       v.capacity,
       COUNT(c.checkin_id)                         AS turnout,
       ROUND(1.0 * COUNT(c.checkin_id) / v.capacity, 3) AS utilization
FROM events e
JOIN venues v ON v.venue_id = e.venue_id
LEFT JOIN checkins c ON c.event_id = e.event_id
GROUP BY e.event_id;

-- Check-ins with the night's date, and arrival hour on a 9 PM-to-3 AM clock.
DROP VIEW IF EXISTS checkin_detail;
CREATE VIEW checkin_detail AS
SELECT c.*,
       e.event_date,
       e.venue_id,
       CAST(substr(c.arrival_time, 1, 2) AS INTEGER) AS arrival_hour,
       CASE WHEN CAST(substr(c.arrival_time, 1, 2) AS INTEGER) >= 21
            THEN CAST(substr(c.arrival_time, 1, 2) AS INTEGER) - 21
            ELSE CAST(substr(c.arrival_time, 1, 2) AS INTEGER) + 3
       END AS hours_after_9pm
FROM checkins c
JOIN events e ON e.event_id = c.event_id;
