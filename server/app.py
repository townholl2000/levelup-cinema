import re
import secrets
from contextlib import closing
from functools import wraps

import psycopg2
from flask import Flask, g, jsonify, request, send_from_directory, session
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

from .catalog import register_catalog
from .database import ROOT, SQL, connect
from .operations import register_operations

HOLD_LIMIT = 8

DASHBOARD = (SQL / "dashboard.sql").read_text(encoding="utf8")


class Problem(Exception):
    def __init__(self, message, status=400):
        self.status = status
        super().__init__(message)


def require(condition, message, status=400):
    if not condition:
        raise Problem(message, status)


def rows(sql, args=()):
    g.cur.execute(sql, args)
    return g.cur.fetchall()


def one(sql, args=()):
    g.cur.execute(sql, args)
    return g.cur.fetchone()


def profile():
    name = g.data.get("name")
    email = g.data.get("email")
    require(
        isinstance(email, str)
        and len(email) <= 128
        and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()),
        "Enter a valid email.",
    )
    require(
        isinstance(name, str) and 2 <= len(name.strip()) <= 64, "Enter a valid name."
    )
    return name.strip(), email.strip().lower()


def create_app(dsn):
    app = Flask(
        __name__, static_folder=str(ROOT / "dist" / "assets"), static_url_path="/assets"
    )
    app.config.update(
        SECRET_KEY=secrets.token_hex(32),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_NAME="cinny_local",
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=450000,
        TRUSTED_HOSTS=["localhost", "127.0.0.1"],
    )

    @app.get("/")
    def home():
        return send_from_directory(ROOT / "dist", "index.html")

    @app.after_request
    def headers(response):
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.errorhandler(Exception)
    def fail(e):
        if isinstance(e, Problem):
            return jsonify(error=str(e)), e.status
        if isinstance(e, HTTPException):
            return jsonify(error=e.description), e.code
        if isinstance(e, psycopg2.errors.UniqueViolation):
            return jsonify(error="This record already exists."), 409
        if isinstance(e, psycopg2.errors.ForeignKeyViolation):
            return jsonify(
                error="Linked records must be kept. Check the selection."
            ), 409
        if isinstance(e, (psycopg2.IntegrityError, psycopg2.DataError)):
            return jsonify(error="Check field values, lengths and dates."), 400
        if isinstance(e, psycopg2.OperationalError):
            return jsonify(error="Database unavailable. Try again."), 503
        app.logger.exception("Request failed")
        return jsonify(error="The operation could not be completed."), 500

    def api(path, method="GET", role=None):
        def decorate(fn):
            @app.route("/api/" + path, methods=[method])
            @wraps(fn)
            def wrapped(**kwargs):
                g.data = {}
                if request.method not in ("GET", "HEAD"):
                    require(
                        request.headers.get("X-Cinny") == "1" and request.is_json,
                        "Expected a JSON application request.",
                        403,
                    )
                    g.data = request.get_json()
                    require(isinstance(g.data, dict), "Invalid data.")
                with closing(connect(dsn)) as con, con, con.cursor() as g.cur:
                    if request.method in ("GET", "HEAD"):
                        g.cur.execute(
                            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
                        )
                    g.user = None
                    if "uid" in session:
                        g.user = one(
                            "SELECT id,name,email,role,active FROM users WHERE id=%s AND version=%s AND active",
                            (session["uid"], session["version"]),
                        )
                        if not g.user:
                            session.clear()
                    if role:
                        require(g.user, "Please sign in again.", 401)
                        require(
                            role == "any" or g.user["role"] == role,
                            "Access denied.",
                            403,
                        )
                    return jsonify(fn(**kwargs))

            return wrapped

        return decorate

    @api("auth/register", "POST")
    def register():
        name, email = profile()
        pw = g.data.get("password")
        require(isinstance(pw, str) and 8 <= len(pw) <= 128, "Use 8 to 128 characters.")
        user = one(
            "INSERT INTO users (name,email,password_hash) VALUES (%s,%s,%s) RETURNING id,version",
            (name, email, generate_password_hash(pw)),
        )
        session.clear()
        session.update(uid=user["id"], version=user["version"])
        return {"ok": True}

    @api("auth/login", "POST")
    def login():
        pw = g.data.get("password")
        email = g.data.get("email")
        require(
            isinstance(email, str) and isinstance(pw, str) and len(pw) <= 128,
            "Enter your email and password.",
        )
        user = one(
            "SELECT id,version,password_hash FROM users WHERE email=%s AND active",
            (email.strip().lower(),),
        )
        require(
            user
            and user["password_hash"]
            and check_password_hash(user["password_hash"], pw),
            "Incorrect credentials or inactive account.",
            401,
        )
        session.clear()
        session.update(uid=user["id"], version=user["version"])
        return {"ok": True}

    @api("auth/logout", "POST")
    def logout():
        session.clear()
        return {"ok": True}

    @api("auth/me", role="any")
    def me():
        return g.user

    @api("auth/profile", "PATCH", "any")
    def update_profile():
        name, email = profile()
        g.cur.execute(
            "UPDATE users SET name=%s,email=%s WHERE id=%s", (name, email, g.user["id"])
        )
        return {"ok": True}

    @api("auth/password", "PATCH", "any")
    def change_password():
        current, new = g.data.get("current"), g.data.get("password")
        require(
            isinstance(current, str) and 1 <= len(current) <= 128,
            "Enter your current password.",
        )
        require(
            isinstance(new, str) and 8 <= len(new) <= 128 and new != current,
            "Use a different password of 8 to 128 characters.",
        )
        user = one(
            "SELECT password_hash,version FROM users WHERE id=%s FOR UPDATE",
            (g.user["id"],),
        )
        require(
            user["version"] == session["version"]
            and check_password_hash(user["password_hash"], current),
            "Current password is incorrect.",
            400,
        )
        result = one(
            """UPDATE users SET password_hash=%s, version=version+1 WHERE id=%s RETURNING version""",
            (generate_password_hash(new), g.user["id"]),
        )
        session["version"] = result["version"]
        return {"ok": True}

    @api("admin/users", role="admin")
    def users():
        return rows(
            "SELECT id,name,email,role,active FROM users WHERE password_hash IS NOT NULL ORDER BY id"
        )

    @api("admin/users/<int:uid>", "PATCH", "admin")
    def access(uid):
        active = g.data.get("active")
        require(type(active) is bool, "Choose an account status.")
        record = one(
            """UPDATE users SET active=%s,version=version+1 WHERE id=%s AND role='customer'
                      RETURNING id,name,email,role,active""",
            (active, uid),
        )
        require(record, "Account cannot be changed.", 409)
        return record

    @api("state")
    def state():
        admin = g.user and g.user["role"] == "admin"
        uid = g.user["id"] if g.user else None
        return dict(
            me=g.user,
            holdLimit=HOLD_LIMIT,
            movies=rows("""SELECT id,title,director,genre_id AS "genreId",year,duration,rating::float AS rating,
                           age,release_date::text AS release,description,art FROM movies ORDER BY id"""),
            halls=rows(
                "SELECT id,name,row_count AS rows,col_count AS columns FROM halls ORDER BY id"
            ),
            genres=rows("SELECT * FROM genres ORDER BY id"),
            sessions=rows(
                """SELECT id,movie_id AS "movieId",hall_id AS "hallId",starts_at::date::text AS date,
                        to_char(starts_at,'HH24:MI') AS time,price,sales,offer FROM screening_offers s
                        WHERE %s OR (sales='open' AND starts_at>localtimestamp) OR EXISTS
                        (SELECT 1 FROM bookings b WHERE b.session_id=s.id AND b.user_id=%s) ORDER BY id""",
                (bool(admin), uid),
            ),
            nextExpiry=one("""SELECT (extract(epoch FROM min(deadline))*1000)::bigint AS ms
                                FROM booking_state WHERE status='pending'""")["ms"],
            serverTime=one(
                "SELECT (extract(epoch FROM clock_timestamp())*1000)::bigint AS ms"
            )["ms"],
            bookings=rows(
                """SELECT o.id,o.user_id AS "userId",o.session_id AS "sessionId",o.seats,o.total,o.status,
                       o.created_at::date::text AS "createdAt",b.expired,
                       CASE WHEN o.status='pending' THEN (extract(epoch FROM b.deadline)*1000)::bigint END AS "expiresAt",
                       CASE WHEN o.status='confirmed' AND d.checked_in_at IS NULL AND d.ends_at>localtimestamp
                            THEN b.ticket_code::text END AS "ticketCode",
                       d.movie_title AS "movieTitle",d.hall_name AS "hallName",d.runtime,
                       (extract(epoch FROM d.ends_at AT TIME ZONE INTERVAL '+05:00')*1000)::bigint AS "endsAt",
                       to_char(d.checked_in_at,'YYYY-MM-DD HH24:MI') AS "checkedInAt",
                       d.request_status AS "refundStatus",d.reason AS "refundReason",p.method
                   FROM orders o JOIN booking_state b ON b.id=o.id JOIN ticket_details d ON d.id=o.id
                   LEFT JOIN payments p ON p.booking_id=o.id AND p.kind='payment'
                   WHERE %s OR o.user_id=%s ORDER BY o.id""",
                (bool(admin), uid),
            ),
            payments=rows(
                """SELECT p.id,p.booking_id AS "bookingId",p.kind,p.method,p.amount,
                          to_char(p.created_at,'YYYY-MM-DD HH24:MI') AS "createdAt", b.user_id AS "userId"
                   FROM payments p JOIN bookings b ON b.id=p.booking_id
                   WHERE %s OR b.user_id=%s ORDER BY p.id""",
                (bool(admin), uid),
            ),
            occupied=rows("""SELECT b.session_id AS id,array_agg(st.label) AS labels FROM booking_state b
                          JOIN sessions s ON s.id=b.session_id JOIN booking_seats bs ON bs.booking_id=b.id
                          JOIN seats st ON st.id=bs.seat_id WHERE b.status<>'cancelled' AND s.starts_at>localtimestamp
                          GROUP BY b.session_id"""),
            reviews=rows("""SELECT id,user_id AS "userId",movie_id AS "movieId",rating,text,
                          created_at::date::text AS "createdAt" FROM reviews ORDER BY id"""),
            users=rows(
                "SELECT id,name FROM users WHERE %s OR id IN (SELECT user_id FROM reviews)",
                (bool(admin),),
            ),
            news=rows("""SELECT id,movie_id AS "movieId",title,text,published_at::date::text AS "createdAt"
                         FROM news ORDER BY published_at DESC,id DESC"""),
        )

    @api("bookings", "POST", "customer")
    def book():
        sid, labels = g.data.get("sessionId"), g.data.get("seats")
        require(
            type(sid) is int
            and isinstance(labels, list)
            and 1 <= len(labels) <= HOLD_LIMIT
            and all(isinstance(x, str) and len(x) <= 3 for x in labels)
            and len(set(labels)) == len(labels),
            f"Select 1 to {HOLD_LIMIT} distinct seats.",
        )
        # Lock this screening until commit. A second buyer then sees the first order.
        one("SELECT id FROM sessions WHERE id=%s FOR UPDATE", (sid,))
        show = one(
            """SELECT * FROM screening_offers WHERE id=%s AND sales='open'
                      AND starts_at>clock_timestamp()::timestamp""",
            (sid,),
        )
        require(
            show and show["offer"] == g.data.get("offer"),
            "This screening changed or sales closed. Review the showtime and choose seats again.",
            409,
        )
        held = one(
            """SELECT coalesce(sum(tickets),0) AS n FROM orders
                      WHERE user_id=%s AND session_id=%s AND status='pending'""",
            (g.user["id"], sid),
        )["n"]
        require(
            held + len(labels) <= HOLD_LIMIT,
            f"Up to {HOLD_LIMIT} unpaid seats per screening. Pay or release your other holds.",
            409,
        )
        valid = rows(
            """SELECT st.id FROM seats st WHERE hall_id=%s AND label=ANY(%s) AND NOT EXISTS
                   (SELECT 1 FROM booking_seats bs JOIN booking_state b ON b.id=bs.booking_id
                    WHERE bs.seat_id=st.id AND b.session_id=%s AND b.status<>'cancelled')""",
            (show["hall_id"], labels, sid),
        )
        require(
            len(valid) == len(labels),
            "Some seats are unavailable. Check your selection.",
            409,
        )
        result = one(
            """INSERT INTO bookings(user_id,session_id,movie_title,hall_name,runtime)
               VALUES(%s,%s,%s,%s,%s) RETURNING id,status""",
            (g.user["id"], sid, show["title"], show["hall_name"], show["duration"]),
        )
        g.cur.execute(
            """INSERT INTO booking_seats (booking_id,seat_id,unit_price)
                         SELECT %s,unnest(%s::int[]),%s""",
            (result["id"], [x["id"] for x in valid], show["price"]),
        )
        result["total"] = show["price"] * len(valid)
        return result

    @api("bookings/<int:bid>", "PATCH", "any")
    def status(bid):
        require(g.data.get("status") == "cancelled", "Access denied.", 403)
        lock_show(bid)
        result = one(
            """UPDATE bookings b SET status='cancelled' FROM booking_state v
               WHERE b.id=v.id AND b.id=%s AND b.status='pending' AND v.status='pending'
                 AND (%s OR b.user_id=%s) RETURNING b.id,b.status""",
            (bid, g.user["role"] == "admin", g.user["id"]),
        )
        require(result, "This booking cannot be changed.", 409)
        return result

    def lock_show(bid):
        # All seat sales and refunds take the same lock as seat reservations.
        row = one(
            """SELECT s.id FROM sessions s JOIN bookings b ON b.session_id=s.id
                   WHERE b.id=%s AND (b.user_id=%s OR %s) FOR UPDATE OF s""",
            (bid, g.user["id"], g.user["role"] == "admin"),
        )
        require(row, "Booking unavailable.", 409)

    @api("bookings/<int:bid>/pay", "POST", "customer")
    def pay(bid):
        method = g.data.get("method")
        require(
            method in ("Kaspi QR", "Bank Card", "Apple Pay"),
            "Choose a demo payment method.",
        )
        lock_show(bid)
        order = one(
            """UPDATE bookings b SET status='confirmed',ticket_code=gen_random_uuid()
                     FROM booking_state v WHERE b.id=v.id AND b.id=%s AND b.user_id=%s
                     AND b.status='pending' AND v.status='pending' AND v.deadline>clock_timestamp()
                     RETURNING b.id""",
            (bid, g.user["id"]),
        )
        require(order, "Hold expired or already processed. Check My Tickets.", 409)
        return one(
            """INSERT INTO payments(booking_id,kind,method,amount,actor_id)
                      SELECT id,'payment',%s,total,%s FROM orders WHERE id=%s
                      RETURNING id,amount,kind""",
            (method, g.user["id"], bid),
        )

    register_operations(api, require, one, lock_show)

    @api("movies/<int:mid>/review", "PUT", "customer")
    def review(mid):
        rating, text = g.data.get("rating"), g.data.get("text")
        require(
            type(rating) is int
            and 1 <= rating <= 10
            and isinstance(text, str)
            and 0 < len(text.strip()) <= 1000,
            "Check rating and review.",
        )
        require(
            one(
                """SELECT id FROM ticket_details
                      WHERE user_id=%s AND movie_id=%s AND status='confirmed'
                      AND ends_at <= clock_timestamp()::timestamp LIMIT 1""",
                (g.user["id"], mid),
            ),
            "Reviews open after your confirmed screening ends.",
            403,
        )
        return one(
            """INSERT INTO reviews(user_id,movie_id,rating,text) VALUES (%s,%s,%s,%s)
                      ON CONFLICT (user_id,movie_id) DO UPDATE SET rating=excluded.rating,text=excluded.text,
                      created_at=now() RETURNING id""",
            (g.user["id"], mid, rating, text.strip()),
        )

    @api("reviews/<int:rid>", "DELETE", "any")
    def delete_review(rid):
        result = one(
            "DELETE FROM reviews WHERE id=%s AND (user_id=%s OR %s) RETURNING id",
            (rid, g.user["id"], g.user["role"] == "admin"),
        )
        require(result, "Cannot remove this review.", 403)
        return result

    @api("admin/dashboard", role="admin")
    def dashboard():
        days = request.args.get("days", 7, type=int)
        film = request.args.get("movieId", type=int)
        require(days in (1, 7, 30), "Choose a valid period.")
        return one(DASHBOARD, {"days": days, "film": film})

    register_catalog(api, require, one)
    return app
