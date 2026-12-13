"""Real PostgreSQL integration tests. Only a temporary cluster is used."""

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

from server.app import create_app
from server.database import connect, initialize, local_database


def send(client, verb, path, **body):
    return client.open("/api/" + path, method=verb, json=body, headers={"X-Cinny": "1"})


class TestCinema(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        root = Path(stack.enter_context(TemporaryDirectory()))
        with patch.dict(os.environ, {"CINEMA_PG_PORT": "55447"}):
            dsn = stack.enter_context(local_database(root))
        initialize(dsn)
        cls.dsn = dsn
        cls.app = create_app(dsn)

    def setUp(self):
        self.staff, self.viewer, self.other = [self.app.test_client() for _ in range(3)]
        for client, mail, pw in [
            (self.staff, "admin", "CinemaDemo42!"),
            (self.viewer, "viewer", "ViewerDemo42!"),
        ]:
            self.assertEqual(
                send(
                    client,
                    "POST",
                    "auth/login",
                    email=mail + "@cinny.test",
                    password=pw,
                ).status_code,
                200,
            )
        self.assertEqual(
            send(
                self.other,
                "POST",
                "auth/register",
                email=self._testMethodName + "@example.test",
                name="Local Viewer",
                password="TestOnly42!",
            ).status_code,
            200,
        )
        state = self.viewer.get("/api/state").json
        self.show = next(
            s for s in state["sessions"] if s["movieId"] == 6 and s["time"] == "09:30"
        )

    def test_race_and_cancellation(self):
        gate = Barrier(2)

        def reserve(client):
            gate.wait(timeout=10)
            return send(
                client,
                "POST",
                "bookings",
                sessionId=self.show["id"],
                offer=self.show["offer"],
                seats=["A1", "A2"],
                total=1,
            )

        people = [self.viewer, self.other]
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(reserve, people))
        self.assertEqual(sorted(r.status_code for r in results), [200, 409])
        winner = next(i for i, r in enumerate(results) if r.status_code == 200)
        order = results[winner].json
        self.assertEqual(order["total"], self.show["price"] * 2)
        path = f"bookings/{order['id']}"
        self.assertEqual(
            send(people[1 - winner], "PATCH", path, status="cancelled").status_code, 409
        )
        self.assertEqual(
            send(people[winner], "PATCH", path, status="cancelled").status_code, 200
        )
        self.assertEqual(
            send(
                people[1 - winner],
                "POST",
                "bookings",
                sessionId=self.show["id"],
                offer=self.show["offer"],
                seats=["A1"],
            ).status_code,
            200,
        )

    def test_dashboard_and_permissions(self):
        url = "/api/admin/dashboard?days=7&movieId=6"
        self.assertEqual(self.app.test_client().get(url).status_code, 401)
        self.assertEqual(self.viewer.get(url).status_code, 403)
        self.assertEqual(
            send(self.viewer, "POST", "admin/catalog/genres", name="Test").status_code,
            403,
        )
        self.assertEqual(
            send(
                self.viewer,
                "POST",
                "bookings",
                sessionId=self.show["id"],
                offer=self.show["offer"],
                seats=["A3", "T99"],
            ).status_code,
            409,
        )
        before = self.staff.get(url).json
        order = send(
            self.viewer,
            "POST",
            "bookings",
            sessionId=self.show["id"],
            offer=self.show["offer"],
            seats=["A3", "A4"],
        ).json
        self.assertNotIn(
            order["id"],
            [o["id"] for o in self.other.get("/api/state").json["bookings"]],
        )
        path = f"bookings/{order['id']}"
        self.assertEqual(
            send(self.viewer, "PATCH", path, status="confirmed").status_code, 403
        )
        self.assertEqual(
            send(self.staff, "PATCH", path, status="confirmed").status_code, 403
        )
        self.assertEqual(
            send(self.other, "POST", path + "/pay", method_name="wrong").status_code,
            400,
        )
        self.assertEqual(
            send(self.other, "POST", path + "/pay", method="Kaspi QR").status_code, 409
        )
        result = send(self.viewer, "POST", path + "/pay", method="Kaspi QR", amount=1)
        self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual(result.json["amount"], order["total"])
        self.assertEqual(
            send(self.viewer, "POST", path + "/pay", method="Apple Pay").status_code,
            409,
        )
        after = self.staff.get(url).json
        self.assertEqual(after["count"], before["count"] + 1)
        self.assertEqual(after["sold"], before["sold"] + 2)
        self.assertEqual(after["sum"], before["sum"] + order["total"])
        self.assertEqual(len(after["daily"]), 7)
        self.assertEqual(after["sum"], sum(i["amount"] for i in after["daily"]))
        self.assertEqual(len(after["groups"]), 1)
        self.assertEqual(
            len(self.staff.get("/api/admin/dashboard?days=30").json["daily"]), 30
        )

        self.assertEqual(send(self.viewer, "POST", path + "/refund").status_code, 403)
        self.assertEqual(send(self.staff, "POST", path + "/refund").status_code, 200)
        self.assertEqual(send(self.staff, "POST", path + "/refund").status_code, 409)
        restored = self.staff.get(url).json
        self.assertEqual(
            (restored["sum"], restored["sold"]), (before["sum"], before["sold"])
        )
        state = self.viewer.get("/api/state").json
        ledger = [p for p in state["payments"] if p["bookingId"] == order["id"]]
        self.assertEqual([p["kind"] for p in ledger], ["payment", "refund"])
        self.assertFalse(
            next(o for o in state["bookings"] if o["id"] == order["id"])["ticketCode"]
        )
        self.assertFalse(self.other.get("/api/state").json["payments"])
        self.assertEqual(
            send(
                self.other,
                "POST",
                "bookings",
                sessionId=self.show["id"],
                offer=self.show["offer"],
                seats=["A4"],
            ).status_code,
            200,
        )

    def test_expiry(self):
        payload = dict(
            sessionId=self.show["id"], offer=self.show["offer"], seats=["A5"]
        )
        order = send(self.viewer, "POST", "bookings", **payload).json
        with closing(connect(self.dsn)) as db, db, db.cursor() as cur:
            cur.execute(
                "UPDATE bookings SET created_at=now()-interval '601 seconds' WHERE id=%s",
                (order["id"],),
            )
        self.assertEqual(
            send(
                self.viewer, "POST", f"bookings/{order['id']}/pay", method="Bank Card"
            ).status_code,
            409,
        )
        state = self.viewer.get("/api/state").json
        self.assertTrue(
            next(o for o in state["bookings"] if o["id"] == order["id"])["expired"]
        )
        self.assertEqual(
            send(self.other, "POST", "bookings", **payload).status_code, 200
        )

    def test_duplicate_payment(self):
        order = send(
            self.viewer,
            "POST",
            "bookings",
            sessionId=self.show["id"],
            offer=self.show["offer"],
            seats=["A6"],
        ).json
        gate = Barrier(2)

        def pay(_):
            client = self.app.test_client()
            send(
                client,
                "POST",
                "auth/login",
                email="viewer@cinny.test",
                password="ViewerDemo42!",
            )
            gate.wait(timeout=10)
            return send(
                client, "POST", f"bookings/{order['id']}/pay", method="Bank Card"
            ).status_code

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(pay, range(2))), [200, 409])

    def test_catalog(self):
        url = "admin/catalog/"

        def add(table, **payload):
            r = send(self.staff, "POST", url + table, **payload)
            self.assertEqual(r.status_code, 200, r.json)
            return r.json["id"]

        genre = add("genres", name="Musical")
        hall = add("halls", name="Test cinema", rows=3, columns=9)
        film = add(
            "movies",
            genreId=genre,
            title="New film",
            year=2025,
            duration=123,
            age="12+",
            director="Test",
            rating=8.3,
            release="2025-01-01",
            description="A musical.",
        )
        data = dict(
            hallId=hall, movieId=film, date=self.show["date"], time="12:00", price=1200
        )
        sid = add("sessions", **data)
        data["time"] = "13:00"
        self.assertEqual(
            send(self.staff, "POST", url + "sessions", **data).status_code, 409
        )
        self.assertEqual(
            send(self.staff, "DELETE", url + f"movies/{film}").status_code, 409
        )
        for tab, i in [
            ("sessions", sid),
            ("movies", film),
            ("halls", hall),
            ("genres", genre),
        ]:
            self.assertEqual(
                send(self.staff, "DELETE", url + f"{tab}/{i}").status_code, 200
            )

    def test_profile_and_access(self):
        uid = self.other.get("/api/auth/me").json["id"]
        self.assertEqual(
            send(
                self.other,
                "PATCH",
                "auth/profile",
                name="Updated name",
                email="new@example.test",
            ).status_code,
            200,
        )
        self.assertEqual(self.other.get("/api/auth/me").json["name"], "Updated name")
        self.assertEqual(
            send(self.staff, "PATCH", f"admin/users/{uid}", active=False).status_code,
            200,
        )
        self.assertEqual(self.other.get("/api/auth/me").status_code, 401)
        self.assertEqual(
            send(self.staff, "PATCH", f"admin/users/{uid}", active=True).status_code,
            200,
        )
        self.assertEqual(self.other.get("/api/auth/me").status_code, 401)
