from pathlib import Path
from tempfile import TemporaryDirectory
import secrets
import unittest

from cloud import hosted_app
from server.database import local_database


class HostedTest(unittest.TestCase):
    def test_bootstrap(self):
        with TemporaryDirectory() as directory, local_database(Path(directory)) as dsn:
            name = "levelup-test.onrender.com"
            url = "https://" + name
            key = secrets.token_hex(32)
            pw = secrets.token_urlsafe(22)
            app = hosted_app(dsn, name, key, pw)
            visitor = app.test_client()

            def login(email, password):
                return visitor.post(
                    "/api/auth/login",
                    json=dict(email=email, password=password),
                    base_url=url,
                    headers={"X-LevelUp": "1"},
                )

            with visitor.get("/", base_url=url) as home:
                self.assertEqual(home.status_code, 200)
            self.assertEqual(visitor.get("/healthz", base_url=url).status_code, 200)
            self.assertEqual(
                visitor.get("/", base_url="https://invalid.test").status_code, 400
            )
            self.assertEqual(
                login("admin@levelup.test", "CinemaDemo42!").status_code, 401
            )
            self.assertEqual(
                login("viewer@levelup.test", "ViewerDemo42!").status_code, 401
            )
            response = login("admin@levelup.test", pw)
            self.assertEqual(response.status_code, 200)
            self.assertIn("Secure", response.headers["Set-Cookie"])
            self.assertEqual(
                visitor.get("/api/admin/dashboard", base_url=url).status_code, 200
            )
            app = hosted_app(dsn, name, key, secrets.token_urlsafe(22))
            visitor = app.test_client()
            self.assertEqual(login("admin@levelup.test", pw).status_code, 200)
            self.assertEqual(
                visitor.get("/api/state", base_url=url).json["me"]["role"], "admin"
            )
            self.assertEqual(
                visitor.post(
                    "/api/auth/register",
                    json={
                        "name": "QA User",
                        "email": "qa@example.test",
                        "password": secrets.token_urlsafe(16),
                    },
                    base_url=url,
                    headers={"X-LevelUp": "1"},
                ).status_code,
                200,
            )
            self.assertEqual(
                visitor.get("/api/admin/dashboard", base_url=url).status_code, 403
            )
