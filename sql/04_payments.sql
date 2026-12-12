-- Run once inside the installation transaction, after the original schema and seed.
SET search_path = cinema, public;
ALTER TABLE bookings ADD COLUMN ticket_code uuid UNIQUE;
UPDATE bookings SET ticket_code = gen_random_uuid() WHERE status = 'confirmed';
CREATE TABLE payments (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    booking_id integer NOT NULL REFERENCES bookings,
    kind text NOT NULL CHECK (kind IN ('payment','refund')),
    method text NOT NULL CHECK (method IN ('Kaspi QR','Bank Card','Apple Pay')),
    amount bigint NOT NULL CHECK (amount > 0),
    actor_id integer NOT NULL REFERENCES users,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (booking_id,kind)
);
CREATE INDEX payment_time ON payments(created_at DESC);
-- Reads reflect expiry even when there is no worker running.
CREATE VIEW booking_state AS
SELECT b.id,b.user_id,b.session_id,b.created_at,b.ticket_code,
       CASE WHEN b.status='pending' AND t.deadline<=statement_timestamp()
            THEN 'cancelled' ELSE b.status END AS status,
       t.deadline, b.status='pending' AND t.deadline<=statement_timestamp() AS expired
FROM bookings b JOIN sessions s ON s.id=b.session_id
CROSS JOIN LATERAL (SELECT least(b.created_at + interval '10 minutes',
  s.starts_at AT TIME ZONE INTERVAL '+05:00') AS deadline) t;
CREATE OR REPLACE VIEW orders AS
SELECT b.id,b.user_id,b.session_id,b.status,b.created_at,
       count(*)::int AS tickets,sum(bs.unit_price) AS total,
       array_agg(st.label ORDER BY st.id) AS seats
FROM booking_state b JOIN booking_seats bs ON bs.booking_id=b.id JOIN seats st ON st.id=bs.seat_id
GROUP BY b.id,b.user_id,b.session_id,b.status,b.created_at;
