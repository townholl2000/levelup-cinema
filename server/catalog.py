import re

from flask import g
from psycopg2 import sql

# All database identifiers originate in this fixed map.
FIELDS = {
    "genres": {"name": "name"},
    "halls": {"name": "name", "rows": "row_count", "columns": "col_count"},
    "movies": {
        "title": "title",
        "director": "director",
        "genreId": "genre_id",
        "year": "year",
        "duration": "duration",
        "rating": "rating",
        "age": "age",
        "release": "release_date",
        "description": "description",
        "art": "art",
    },
    "sessions": {
        "movieId": "movie_id",
        "hallId": "hall_id",
        "starts": "starts_at",
        "price": "price",
    },
}


def register_catalog(api, require, one):
    def write(table, pk=None):
        require(table in FIELDS, "Unknown catalog.", 404)
        # Serialize edits to the programme, then check all affected time intervals.
        g.cur.execute("SELECT pg_advisory_xact_lock(715104)")
        if pk and table == "sessions":
            one("SELECT id FROM sessions WHERE id=%s FOR UPDATE", (pk,))
            require(
                not one("SELECT id FROM bookings WHERE session_id=%s LIMIT 1", (pk,)),
                "This screening already has bookings.",
                409,
            )
        if pk and table == "halls":
            g.cur.execute("SELECT id FROM sessions WHERE hall_id=%s FOR UPDATE", (pk,))
        data = g.data
        if table == "sessions":
            date, time = data.get("date"), data.get("time")
            require(
                isinstance(date, str)
                and isinstance(time, str)
                and re.fullmatch(r"\d{4}-\d\d-\d\d", date)
                and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", time),
                "Check date and time.",
            )
            data["starts"] = date + " " + time
            require(
                one("SELECT %s::timestamp>localtimestamp AS ok", (data["starts"],))[
                    "ok"
                ],
                "Choose a future time.",
            )
        if table == "movies":
            art = data.setdefault("art", "")
            require(
                isinstance(art, str)
                and len(art) <= 342000
                and re.fullmatch(
                    r"(?:[a-z0-9-]*|data:image/(?:jpeg|webp|png);base64,[A-Za-z0-9+/]+=*)",
                    art,
                ),
                "Invalid poster.",
            )
            require(
                isinstance(data.get("release"), str)
                and re.fullmatch(r"\d{4}-\d\d-\d\d", data["release"]),
                "Check release date.",
            )
        vals = []
        for key in FIELDS[table]:
            v = data.get(key)
            if key in (
                "movieId",
                "hallId",
                "genreId",
                "year",
                "duration",
                "price",
                "rows",
                "columns",
            ):
                require(type(v) is int, "Expected a whole number.")
            elif key == "rating":
                require(type(v) in (int, float) and 0 <= v <= 10, "Check rating.")
            else:
                require(
                    isinstance(v, str) and (key == "art" or v.strip()),
                    "Complete all fields.",
                )
                v = v.strip()
            vals.append(v)
        dest = sql.Identifier(table)
        cols = sql.SQL(",").join(map(sql.Identifier, FIELDS[table].values()))
        params = sql.SQL(",").join(sql.Placeholder() for _ in vals)
        if pk is None:
            stmt = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING id").format(
                dest, cols, params
            )
        else:
            stmt = sql.SQL(
                "UPDATE {} SET ({})=ROW({}) WHERE id=%s RETURNING id"
            ).format(dest, cols, params)
            vals.append(pk)
        result = one(stmt, vals)
        require(result, "Record not found.", 404)
        if table in ("sessions", "movies"):
            conflict = one("""WITH times AS (
                SELECT starts_at,release_date,
                  lag(starts_at + duration * interval '1 minute')
                  OVER (PARTITION BY hall_id ORDER BY starts_at) AS previous_end
                FROM sessions s JOIN movies m ON m.id=s.movie_id
            ) SELECT 1 FROM times WHERE starts_at<release_date OR starts_at<previous_end LIMIT 1""")
            require(
                not conflict, "Screenings overlap or precede the release date.", 409
            )
        return result

    @api("admin/catalog/<table>", "POST", "admin")
    def create(table):
        return write(table)

    @api("admin/catalog/<table>/<int:pk>", "PUT", "admin")
    def update(table, pk):
        require(pk > 0, "Invalid record.")
        return write(table, pk)

    @api("admin/catalog/<table>/<int:pk>", "DELETE", "admin")
    def remove(table, pk):
        require(table in FIELDS, "Unknown catalog.", 404)
        result = one(
            sql.SQL("DELETE FROM {} WHERE id=%s RETURNING id").format(
                sql.Identifier(table)
            ),
            (pk,),
        )
        require(result, "Record not found.", 404)
        return result
