"""Render entry point. Never runs the local PostgreSQL launcher."""

import os
from urllib.parse import urlsplit, parse_qs
from waitress import serve
from server.app import create_app
from server.database import initialize


def hosted_app(dsn, hostname, secret, password):
    if not hostname or len(secret) < 32:
        raise RuntimeError("Check RENDER_EXTERNAL_HOSTNAME and SECRET_KEY.")
    if len(password) < 14 or len(password) > 128:
        raise RuntimeError("ADMIN_PASSWORD must have 14 to 128 characters.")
    initialize(dsn, cloud_password=password)
    app = create_app(dsn)
    app.config.update(
        SECRET_KEY=secret,
        SESSION_COOKIE_SECURE=True,
        SESSION_COOKIE_NAME="__Host-levelup",
        TRUSTED_HOSTS=[hostname],
    )

    @app.get("/healthz")
    def health():
        return "OK"

    return app


if __name__ == "__main__":
    url = os.environ["CINEMA_DATABASE_URL"]
    parts = urlsplit(url)
    if (
        parts.scheme not in ("postgres", "postgresql")
        or not parts.hostname
        or parse_qs(parts.query).get("sslmode", [""])[-1]
        not in ("require", "verify-ca", "verify-full")
    ):
        raise RuntimeError(
            "Use a direct PostgreSQL connection string with sslmode=require or verify-full."
        )
    app = hosted_app(
        url,
        os.environ["RENDER_EXTERNAL_HOSTNAME"],
        os.environ["SECRET_KEY"],
        os.environ["ADMIN_PASSWORD"],
    )
    serve(app, host="0.0.0.0", port=int(os.getenv("PORT", "10000")), threads=4)
