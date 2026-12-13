-- Restore the initial classroom dataset in an empty database.
BEGIN;
-- Use an empty database. The application runs both files inside one transaction.
CREATE SCHEMA cinema;
SET search_path = cinema, public;
SET TIME ZONE 5; -- UTC+05:00

CREATE TABLE roles (
    code text PRIMARY KEY CHECK (code IN ('admin','customer')),
    title text NOT NULL UNIQUE
);
CREATE TABLE users (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(64) NOT NULL CHECK (length(trim(name)) >= 2),
    email varchar(128) NOT NULL UNIQUE CHECK (email=lower(trim(email))),
    password_hash text, -- NULL for non-login sample authors
    role text NOT NULL DEFAULT 'customer' REFERENCES roles(code),
    active boolean NOT NULL DEFAULT true,
    version integer NOT NULL DEFAULT 1,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE genres (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(120) NOT NULL CHECK (trim(name)<>'')
);
CREATE UNIQUE INDEX genre_name ON genres(lower(name));
CREATE TABLE movies (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title varchar(120) NOT NULL CHECK (trim(title)<>''),
    director varchar(120) NOT NULL CHECK (trim(director)<>''),
    genre_id integer NOT NULL REFERENCES genres(id),
    year integer NOT NULL CHECK (year BETWEEN 1888 AND 2100),
    duration integer NOT NULL CHECK(duration BETWEEN 1 AND 600),
    rating numeric(3,1) NOT NULL DEFAULT 0 CHECK (rating BETWEEN 0 AND 10),
    age text NOT NULL CHECK(age IN ('0+','6+','12+','16+','18+','21+')),
    release_date date NOT NULL,
    description varchar(1000) NOT NULL CHECK(trim(description)<>''),
    art text NOT NULL DEFAULT ''
);
CREATE UNIQUE INDEX film_title ON movies(lower(title),year);
CREATE TABLE halls (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(120) NOT NULL CHECK(trim(name)<>''),
    row_count int NOT NULL CHECK(row_count BETWEEN 1 AND 20),
    col_count int NOT NULL CHECK(col_count BETWEEN 1 AND 20)
);
CREATE UNIQUE INDEX hall_name ON halls(lower(name));
CREATE TABLE seats (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    hall_id int NOT NULL REFERENCES halls ON DELETE CASCADE,
    label varchar(3) NOT NULL,
    UNIQUE(hall_id,label)
);
CREATE FUNCTION build_seats() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP='UPDATE' AND (OLD.row_count,OLD.col_count)=(NEW.row_count,NEW.col_count) THEN RETURN NEW; END IF;
    DELETE FROM seats WHERE hall_id=NEW.id;
    INSERT INTO seats(hall_id,label)
    SELECT NEW.id, chr(64+r)||c FROM generate_series(1,NEW.row_count) r CROSS JOIN generate_series(1,NEW.col_count) c;
    RETURN NEW;
END $$;
CREATE TRIGGER hall_layout AFTER INSERT OR UPDATE OF row_count,col_count ON halls
FOR EACH ROW EXECUTE FUNCTION build_seats();

CREATE TABLE sessions (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    movie_id int NOT NULL REFERENCES movies,
    hall_id int NOT NULL REFERENCES halls,
    starts_at timestamp NOT NULL,
    price integer NOT NULL CHECK (price BETWEEN 1 AND 1000000),
    UNIQUE(hall_id,starts_at)
);
CREATE INDEX sessions_movie ON sessions(movie_id,starts_at);
CREATE TABLE bookings (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id int NOT NULL REFERENCES users,
    session_id int NOT NULL REFERENCES sessions,
    status text NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','confirmed','cancelled')),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX booking_user ON bookings(user_id);
CREATE INDEX booking_time ON bookings(created_at);
CREATE INDEX booking_session ON bookings(session_id,status);
CREATE TABLE booking_seats (
    booking_id int NOT NULL REFERENCES bookings,
    seat_id int NOT NULL REFERENCES seats,
    unit_price int NOT NULL CHECK(unit_price>0),
    PRIMARY KEY (booking_id,seat_id)
);
CREATE INDEX reserved_seat ON booking_seats(seat_id,booking_id);
CREATE TABLE reviews (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id int NOT NULL REFERENCES users,
    movie_id int NOT NULL REFERENCES movies,
    rating integer NOT NULL CHECK(rating BETWEEN 1 AND 10),
    text varchar(1000) NOT NULL CHECK(trim(text)<>''),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(user_id,movie_id)
);
CREATE TABLE news (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    movie_id int REFERENCES movies,
    title text NOT NULL,
    text text NOT NULL,
    published_at timestamptz NOT NULL DEFAULT now()
);

-- Aggregate seats once per booking before counting orders in the dashboard.
CREATE VIEW orders AS
SELECT b.id,b.user_id,b.session_id,b.status,b.created_at,
       count(*)::int AS tickets,sum(bs.unit_price) AS total,
       array_agg(st.label ORDER BY st.id) AS seats
FROM bookings b JOIN booking_seats bs ON bs.booking_id=b.id JOIN seats st ON st.id=bs.seat_id
GROUP BY b.id;
SET search_path = cinema, public;
SET TIME ZONE 5; -- UTC+05:00
INSERT INTO roles VALUES ('admin','Administrator'),('customer','Viewer');
INSERT INTO users(name,email,role) VALUES
 ('Cinema Manager','admin@cinny.test','admin'),('Alex Miller','viewer@cinny.test','customer'),
 ('Dana Kim','dana@example.test','customer'),('Amir Ospan','amir@example.test','customer'),
 ('Sara Park','sara@example.test','customer');
INSERT INTO genres(name) VALUES ('Sci-fi'),('Animation'),('Thriller'),('Drama'),('Comedy'),('Adventure'),('Action');
INSERT INTO halls(name,row_count,col_count) VALUES ('IMAX',6,10),('Dolby Atmos',6,10),('Classic',6,10),('VIP',4,6);
INSERT INTO movies(art,title,year,genre_id,duration,rating,age,director,description,release_date) VALUES
('dune','Dune: Part Two',2024,1,166,8.5,'16+','Denis Villeneuve','Paul joins Chani and the Fremen on Arrakis. To avenge his family, he must risk making the future he fears come true.',CURRENT_DATE-100),
('spider','Spider-Man: Across the Spider-Verse',2023,2,140,8.6,'12+','Joaquim Dos Santos, Kemp Powers & Justin K. Thompson','Miles Morales meets a whole society of Spider-People. When they disagree on who can be saved, Miles sets his own course across the multiverse.',CURRENT_DATE-100),
('batman','The Batman',2022,3,176,7.8,'16+','Matt Reeves','A string of cryptic clues draws Batman into Gotham’s underworld and forces him to reckon with his family’s past.',CURRENT_DATE-100),
('inside','Inside Out 2',2024,2,96,7.6,'6+','Kelsey Mann','Riley is off to hockey camp. Back at headquarters, Joy and the gang face an unfamiliar feeling called Anxiety.',CURRENT_DATE-100),
('oppenheimer','Oppenheimer',2023,4,180,8.3,'16+','Christopher Nolan','A physicist leads a secret wartime project. Years later, a hearing forces him to revisit the choices that changed his life.',CURRENT_DATE-100),
('interstellar','Interstellar',2014,1,169,8.7,'12+','Christopher Nolan','As Earth becomes uninhabitable, a pilot leaves his family behind to search for a new home beyond the stars.',CURRENT_DATE-100),
('blade','Blade Runner 2049',2017,1,164,8,'18+','Denis Villeneuve','Officer K uncovers a buried secret that sends him across a fading Los Angeles in search of a missing blade runner.',CURRENT_DATE-100),
('flow','Flow',2024,2,85,7.9,'6+','Gints Zilbalodis','As the waters rise, a solitary cat finds refuge on a sailboat with a curious crew of animals.',CURRENT_DATE-100),
('grand','The Grand Budapest Hotel',2014,5,100,8.1,'16+','Wes Anderson','A concierge and his loyal lobby boy become unlikely suspects in an adventure involving a missing painting and a vast inheritance.',CURRENT_DATE-100),
('tenet','Tenet',2020,3,150,7.3,'16+','Christopher Nolan','An agent tracks a trail of objects moving backwards through time and discovers a threat from the future.',CURRENT_DATE-100),
('soul','Soul',2020,2,100,8,'6+','Pete Docter & Kemp Powers','A jazz pianist gets his big break, only to find himself guiding a reluctant soul on a journey through life’s small pleasures.',CURRENT_DATE+8);
-- Schedule relative to the first run, with three months of sales history.
INSERT INTO sessions(movie_id,hall_id,starts_at,price)
SELECT CASE WHEN d>=8 AND h=3 AND k=0 THEN 11
            ELSE 1+mod((h-1)*5+mod(k+2*((h-1)/2),5)+d*3+400,10) END,
       h,current_date+d+(ARRAY[time '09:30','13:00','16:30','20:00','23:15'])[k+1],
       (ARRAY[3500,2800,2200,4800])[h]
FROM generate_series(-90,14) d CROSS JOIN generate_series(1,4) h CROSS JOIN generate_series(0,4) k
ORDER BY d,h,k;
INSERT INTO bookings(user_id,session_id,status,created_at)
SELECT 3+(s.id+i)%3,s.id,
       CASE WHEN (s.id+i)%9=0 THEN 'cancelled'
            WHEN s.starts_at>localtimestamp AND (s.id+i)%3=0 THEN 'pending' ELSE 'confirmed' END,
       least(localtimestamp, s.starts_at - (s.id%4+1)*interval '1 day')
FROM sessions s CROSS JOIN LATERAL generate_series(1,s.id%4) i
WHERE s.starts_at::date <= current_date+2 ORDER BY s.id,i;
WITH ranked AS (
  SELECT *,row_number() OVER (PARTITION BY session_id ORDER BY id) AS rn FROM bookings
)
INSERT INTO booking_seats(booking_id,seat_id,unit_price)
SELECT b.id,st.id,s.price FROM ranked b JOIN sessions s ON s.id=b.session_id
JOIN seats st ON st.hall_id=s.hall_id AND st.label IN
(chr(65+b.rn::int)||'3', CASE WHEN b.id%3<>0 THEN chr(65+b.rn::int)||'4' END);

INSERT INTO reviews(user_id,movie_id,rating,text) VALUES
(3,6,10,'The organ score filled the entire room. I stayed through the credits.'),
(4,6,9,'The messages from home still get me every time.'),
(5,1,9,'The sound of the desert alone was worth the IMAX ticket.'),
(3,2,10,'I kept spotting new details in every world.'),
(4,3,8,'A great rainy detective story.');
INSERT INTO news(movie_id,title,text,published_at) VALUES
(11,'Soul returns for a family weekend','Join us for a family matinee in our Classic hall.',now()),
(6,'Interstellar is back on the big screen','Watch our Christopher Nolan retrospective in IMAX and Dolby Atmos.',now()-interval '2 days'),
(2,'Inside the art of the Spider-Verse','See the watercolor backgrounds and cut-paper edges of a comic book world in motion.',now()-interval '4 days');

UPDATE users SET password_hash='scrypt:32768:8:1$0HWhHKnRqX1Rb1NK$2fa614e6d87c30d4949a6a2dd8af4079f6e539e68427f73052856d72c96cfa231ec3020c300ecd792f680e66dbdab574a52d3178cf22364cb85afcaea28f0a79' WHERE email='viewer@cinny.test';

UPDATE users SET password_hash='scrypt:32768:8:1$m7i89pQwqjpvgmF2$c163abfd3d13985affe025dcafc7673f7f9f3deb14ed7ec6eb61c225ff9cf60fb9903e941e388bf05039d090bf1f5da879b051905fa72702ebf5be03fe4c9047' WHERE email='admin@cinny.test';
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
COMMIT;
