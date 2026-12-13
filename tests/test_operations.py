"""Integration tests on a disposable PostgreSQL cluster. No external DB required."""

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from server.app import create_app
from server.database import SQL, connect, initialize, local_database


def send(client, path, verb="POST", **body):
    return client.open("/api/" + path, method=verb, json=body, headers={"X-Cinny": "1"})


def state(client):
    return client.get("/api/state").get_json()


def staff(app):
    client = app.test_client()
    assert (
        send(
            client, "auth/login", email="admin@cinny.test", password="CinemaDemo42!"
        ).status_code
        == 200
    )
    return client


class Operations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        root = Path(stack.enter_context(TemporaryDirectory()))
        with patch.dict(os.environ, {"CINEMA_PG_PORT": "55458"}):
            cls.dsn = stack.enter_context(local_database(root))
        initialize(cls.dsn)
        cls.app = create_app(cls.dsn)

    def setUp(self):
        self.a = staff(self.app)
        self.email = uuid4().hex + "@example.test"
        self.v = self.app.test_client()
        self.other = self.app.test_client()
        for c, email in [(self.v, self.email), (self.other, "other" + self.email)]:
            self.ok(
                send(
                    c,
                    "auth/register",
                    name="QA viewer",
                    email=email,
                    password="ViewerDemo42!",
                )
            )
        self.hall = self.ok(
            send(
                self.a,
                "admin/catalog/halls",
                name=self._testMethodName,
                rows=6,
                columns=8,
            )
        )["id"]
        self.payload = dict(
            hallId=self.hall,
            movieId=6,
            date=max(s["date"] for s in state(self.a)["sessions"]),
            time="09:00",
            price=3500,
        )
        self.sid = self.ok(send(self.a, "admin/catalog/sessions", **self.payload))["id"]
        self.sessionPath = f"admin/catalog/sessions/{self.sid}"
        self.salePath = f"admin/sessions/{self.sid}/sales"
        self.offer = self.term()

    def ok(self, res):
        self.assertEqual(res.status_code, 200, res.json)
        return res.json

    def term(self):
        return next(
            s["offer"] for s in state(self.a)["sessions"] if s["id"] == self.sid
        )

    def hold(self, seats=("A1",), user=None):
        return send(
            user or self.v,
            "bookings",
            sessionId=self.sid,
            offer=self.offer,
            seats=list(seats),
        )

    def pay(self, seat="A1"):
        bid = self.ok(self.hold([seat]))["id"]
        path = f"bookings/{bid}"
        self.ok(send(self.v, path + "/pay", method="Bank Card"))
        return path

    def ticket(self):
        return state(self.v)["bookings"][-1]

    def sql(self, query, args=()):
        with closing(connect(self.dsn)) as db, db, db.cursor() as cur:
            cur.execute(query, args)
            return cur.fetchone() if cur.description else None

    def test_changed_price_time_or_movie(self):
        for updates in [dict(price=4000), dict(time="12:00"), dict(movieId=1)]:
            self.payload.update(updates)
            self.ok(send(self.a, self.sessionPath, "PUT", **self.payload))
            self.assertEqual(self.hold().status_code, 409)
            self.assertFalse(state(self.v)["bookings"])
            self.offer = self.term()
        self.assertEqual(self.ok(self.hold())["total"], 4000)
        self.assertEqual(
            send(self.a, self.sessionPath, "PUT", **self.payload).status_code, 409
        )

    def test_hold_limit_and_release(self):
        self.assertEqual(
            self.hold(["A1"] + [f"B{i}" for i in range(1, 9)]).status_code, 400
        )
        bid = self.ok(self.hold([f"A{i}" for i in range(1, 7)]))["id"]
        self.ok(self.hold(["B1", "B2"]))
        self.assertEqual(self.hold(["C1"]).status_code, 409)
        self.ok(self.hold(["C1"], self.other))
        self.ok(send(self.v, f"bookings/{bid}", "PATCH", status="cancelled"))
        self.ok(self.hold(["A1", "A2"]))

    def test_archive_expired_show(self):
        bid = self.ok(self.hold())["id"]
        self.sql(
            "UPDATE bookings SET created_at=now()-interval '11 minutes' WHERE id=%s",
            (bid,),
        )
        result = self.ok(
            send(
                self.a,
                self.sessionPath,
                "PUT",
                **dict(self.payload, price=4000, time="11:00"),
            )
        )
        self.assertNotEqual(result["id"], self.sid)
        self.assertTrue(self.ticket()["expired"])
        self.assertEqual(self.hold().status_code, 409)
        self.assertEqual(self.ticket()["sessionId"], self.sid)
        self.assertEqual(self.ticket()["total"], 3500)

    def test_pause_resume_and_cancel(self):
        path = self.pay()
        self.ok(send(self.v, path + "/refund-request", reason="Change of plan"))
        self.ok(self.hold(["A2"]))
        self.assertEqual(
            send(self.v, self.salePath, "PATCH", sales="cancelled").status_code, 403
        )
        self.ok(send(self.a, self.salePath, "PATCH", sales="paused"))
        self.assertEqual(self.hold(["A3"]).status_code, 409)
        self.ok(send(self.a, self.salePath, "PATCH", sales="open"))
        self.ok(self.hold(["A3"]))
        result = self.ok(send(self.a, self.salePath, "PATCH", sales="cancelled"))
        self.assertEqual((result["refunds"], result["cancelledOrders"]), (1, 3))
        self.assertTrue(
            all(
                b["status"] == "cancelled" and not b["ticketCode"]
                for b in state(self.v)["bookings"]
            )
        )
        self.assertEqual(state(self.v)["bookings"][0]["refundStatus"], "approved")
        self.assertEqual(
            send(self.a, self.salePath, "PATCH", sales="cancelled").status_code, 409
        )
        self.ok(send(self.a, "admin/catalog/sessions", **self.payload))

    def test_refund_ownership_decisions(self):
        path = self.pay()
        req = path + "/refund-request"
        self.assertEqual(send(self.other, req).status_code, 409)
        self.ok(send(self.v, req, reason="Schedule"))
        self.assertEqual(send(self.v, req).status_code, 409)
        self.assertEqual(self.ticket()["refundStatus"], "requested")
        self.assertEqual(send(self.v, path + "/decline").status_code, 403)
        self.ok(send(self.a, path + "/decline"))
        self.assertEqual(self.ticket()["refundStatus"], "declined")
        self.assertTrue(self.ticket()["ticketCode"])
        path = self.pay("B3")
        code = self.ticket()["ticketCode"]
        self.ok(send(self.v, path + "/refund-request"))
        self.ok(send(self.a, path + "/refund"))
        self.assertEqual(self.ticket()["refundStatus"], "approved")
        self.assertEqual(
            send(self.a, "admin/tickets/verify", code=code).status_code, 404
        )
        self.assertEqual(send(self.a, path + "/refund").status_code, 409)
        self.assertEqual(
            sum(t["kind"] == "refund" for t in state(self.v)["payments"]), 1
        )

    def test_one_entry(self):
        path = self.pay()
        code = self.ticket()["ticketCode"]
        check = "admin/tickets/verify"
        admit = "admin/tickets/check-in"
        self.assertEqual(send(self.v, check, code=code).status_code, 403)
        self.assertEqual(send(self.a, check, code=code[:10]).status_code, 400)
        self.assertEqual(self.ok(send(self.a, check, code=code))["status"], "early")
        self.assertEqual(send(self.a, admit, code=code).status_code, 409)
        self.sql(
            "UPDATE sessions SET starts_at=localtimestamp+interval '10 minutes' WHERE id=%s",
            (self.sid,),
        )
        self.ok(send(self.v, path + "/refund-request"))
        self.assertEqual(self.ok(send(self.a, check, code=code))["status"], "refund")
        self.assertEqual(send(self.a, admit, code=code).status_code, 409)
        self.ok(send(self.a, path + "/decline"))
        self.assertEqual(self.ok(send(self.a, check, code=code))["status"], "valid")
        gate = Barrier(2)

        def enter(_):
            admin = staff(self.app)
            gate.wait(timeout=10)
            return send(admin, admit, code=code).status_code

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(enter, range(2))), [200, 409])
        self.assertEqual(self.ok(send(self.a, check, code=code))["status"], "used")
        self.assertFalse(self.ticket()["ticketCode"])
        self.assertEqual(send(self.a, path + "/refund").status_code, 409)

    def test_review_after_show_and_snapshot(self):
        body = dict(text="Good film", rating=9)
        path = "movies/6/review"
        self.assertEqual(
            send(self.v, "movies/11/review", "PUT", **body).status_code, 403
        )
        self.pay()
        code = self.ticket()["ticketCode"]
        self.assertEqual(send(self.v, path, "PUT", **body).status_code, 403)
        self.ok(
            send(
                self.a,
                f"admin/catalog/halls/{self.hall}",
                "PUT",
                name="Renamed room",
                rows=6,
                columns=8,
            )
        )
        self.assertEqual(self.ticket()["hallName"], self._testMethodName)
        self.sql(
            "UPDATE sessions SET starts_at=localtimestamp-interval '6 hours' WHERE id=%s",
            (self.sid,),
        )
        self.assertFalse(self.ticket()["ticketCode"])
        self.assertEqual(
            self.ok(send(self.a, "admin/tickets/verify", code=code))["status"], "ended"
        )
        self.ok(send(self.v, path, "PUT", **body))
        self.ok(send(self.v, path, "PUT", rating=7, text="Edited"))
        self.assertEqual(send(self.other, path, "PUT", **body).status_code, 403)

    def test_password_old_sessions_and_news(self):
        user = self.app.test_client()
        self.ok(send(user, "auth/login", email=self.email, password="ViewerDemo42!"))
        self.assertEqual(
            send(
                self.v, "auth/password", "PATCH", current="wrong", password="Changed42!"
            ).status_code,
            400,
        )
        self.ok(
            send(
                self.v,
                "auth/password",
                "PATCH",
                current="ViewerDemo42!",
                password="Changed42!",
            )
        )
        self.assertEqual(user.get("/api/auth/me").status_code, 401)
        self.assertEqual(self.v.get("/api/auth/me").status_code, 200)
        self.assertEqual(
            send(
                user, "auth/login", email=self.email, password="ViewerDemo42!"
            ).status_code,
            401,
        )
        self.ok(send(user, "auth/login", email=self.email, password="Changed42!"))
        path = "admin/catalog/news"
        story = dict(title="Cinema update", text="Special event")
        self.assertEqual(send(self.v, path, **story).status_code, 403)
        nid = self.ok(send(self.a, path, **story))["id"]
        self.ok(send(self.a, path + "/" + str(nid), "PUT", movieId=6, **story))
        self.assertEqual(
            next(i["movieId"] for i in state(self.v)["news"] if i["id"] == nid), 6
        )
        self.ok(send(self.a, path + "/" + str(nid), "DELETE"))
        self.assertNotIn(nid, [i["id"] for i in state(self.v)["news"]])


class Upgrade(unittest.TestCase):
    def test_upgrade_preserves_orders_and_restores(self):
        with (
            TemporaryDirectory() as folder,
            patch.dict(os.environ, {"CINEMA_PG_PORT": "55459"}),
            local_database(Path(folder)) as dsn,
        ):
            with closing(connect(dsn)) as db, db, db.cursor() as cur:
                for file in ("01_schema.sql", "02_seed.sql", "04_payments.sql"):
                    cur.execute((SQL / file).read_text(encoding="utf8"))
                cur.execute(
                    "SELECT id,ticket_code FROM bookings WHERE status='confirmed' ORDER BY id DESC LIMIT 1"
                )
                old = cur.fetchone()
                cur.execute(
                    """INSERT INTO payments(booking_id,kind,method,amount,actor_id)
                               SELECT id,'payment','Apple Pay',total,user_id FROM orders WHERE id=%s""",
                    (old["id"],),
                )
            initialize(dsn)
            initialize(dsn)
            with closing(connect(dsn)) as db, db, db.cursor() as cur:
                cur.execute(
                    "SELECT b.id,b.ticket_code FROM bookings b JOIN payments p ON p.booking_id=b.id"
                )
                self.assertEqual(cur.fetchone(), old)
                cur.execute(
                    "SELECT count(*) AS n FROM bookings WHERE movie_title IS NULL OR hall_name IS NULL"
                )
                self.assertEqual(cur.fetchone()["n"], 0)
        with (
            TemporaryDirectory() as folder,
            patch.dict(os.environ, {"CINEMA_PG_PORT": "55459"}),
            local_database(Path(folder)) as dsn,
        ):
            with closing(connect(dsn)) as db, db, db.cursor() as cur:
                cur.execute((SQL / "restore.sql").read_text(encoding="utf8"))
            initialize(dsn)
            self.assertTrue(state(staff(create_app(dsn)))["sessions"])
