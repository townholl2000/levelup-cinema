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
