-- Applied once under the initialization lock for both local and hosted installs.
SET search_path = cinema, public;
ALTER TABLE sessions ADD COLUMN sales text NOT NULL DEFAULT 'open'
    CHECK (sales IN ('open','paused','cancelled'));
ALTER TABLE sessions DROP CONSTRAINT sessions_hall_id_starts_at_key;
CREATE UNIQUE INDEX reserved_show_time ON sessions(hall_id, starts_at)
    WHERE sales <> 'cancelled';

-- A cancelled screening remains the source of all historical orders.
-- Product names and runtime are kept as they were when the seats were held.
ALTER TABLE bookings
    ADD COLUMN movie_title text,
    ADD COLUMN hall_name text,
    ADD COLUMN runtime integer,
    ADD COLUMN checked_in_at timestamptz,
    ADD COLUMN checked_in_by integer REFERENCES users,
    ADD CONSTRAINT admission_actor CHECK ((checked_in_at IS NULL) = (checked_in_by IS NULL));
UPDATE bookings b SET movie_title=m.title, hall_name=h.name, runtime=m.duration
FROM sessions s JOIN movies m ON m.id=s.movie_id JOIN halls h ON h.id=s.hall_id
WHERE b.session_id=s.id;
ALTER TABLE bookings ALTER COLUMN movie_title SET NOT NULL,
    ALTER COLUMN hall_name SET NOT NULL, ALTER COLUMN runtime SET NOT NULL;
CREATE TABLE refund_requests (
    booking_id int PRIMARY KEY REFERENCES bookings,
    reason varchar(500) NOT NULL DEFAULT '',
    status text NOT NULL DEFAULT 'requested' CHECK (status IN ('requested','declined','approved')),
    requested_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    handled_at timestamptz,
    handled_by int REFERENCES users,
    CHECK ((status='requested') = (handled_at IS NULL)),
    CHECK ((handled_at IS NULL) = (handled_by IS NULL))
);
-- Compare the exact terms shown to a viewer with the current catalogue under lock.
CREATE VIEW screening_offers AS
SELECT s.*, m.title, m.duration, h.name AS hall_name,
       md5(json_build_array(s.id,s.movie_id,s.hall_id,s.starts_at,s.price,
              s.sales,m.title,m.duration,h.name,h.row_count,h.col_count)::text) AS offer
FROM sessions s JOIN movies m ON m.id=s.movie_id JOIN halls h ON h.id=s.hall_id;
CREATE VIEW ticket_details AS
SELECT b.*,s.movie_id,s.starts_at,s.sales,
       s.starts_at + b.runtime * interval '1 minute' AS ends_at,
       CASE WHEN r.status='requested' AND s.starts_at <= localtimestamp THEN 'expired'
            ELSE r.status END AS request_status,r.reason
FROM bookings b JOIN sessions s ON s.id=b.session_id
LEFT JOIN refund_requests r ON r.booking_id=b.id;
