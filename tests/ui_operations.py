"""Extra Cinny UI tests on isolated local data. No payment provider or real camera."""

import base64
import logging
import os
import tempfile
from contextlib import closing
from pathlib import Path
from threading import Thread

import ui_smoke as ui
from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

from server.app import create_app
from server.database import connect, initialize, local_database


def check(guest, admin, dsn, url):
    def sql(query, *args):
        with closing(connect(dsn)) as conn, conn, conn.cursor() as cur:
            cur.execute(query, args)
            if cur.description:
                return cur.fetchall()

    def send(p, path, verb="POST", **data):
        r = p.request.fetch(
            url + "/api/" + path, method=verb, data=data, headers={"X-Cinny": "1"}
        )
        assert r.ok, (r.status, r.text()[:120])
        return r.json()

    def get(p):
        return p.request.get(url + "/api/state").json()

    def go(p, path, selector):
        p.goto(url + "/#/" + path)
        p.locator(selector).first.wait_for()

    def sizes(p, name):
        for w, h in [(1440, 900), (1024, 768), (390, 844), (360, 760)]:
            p.set_viewport_size({"width": w, "height": h})
            ui.fit(p)
        p.set_viewport_size({"width": 1440, "height": 900})
        print(name, "OK", flush=True)

    def snap(p, name):
        if os.environ.get("CINNY_SHOTS"):
            p.wait_for_timeout(350)
            p.screenshot(path=os.path.join(os.environ["CINNY_SHOTS"], name + ".png"))

    a, v = admin, guest
    send(v, "auth/login", email="viewer@cinny.test", password="ViewerDemo42!")
    send(a, "auth/login", email="admin@cinny.test", password="CinemaDemo42!")
    go(v, "", ".hero")
    expect(v.locator(".bar .brand")).to_have_text("Cinny")
    assert "Cinny" in v.title()
    snap(v, "home")
    day = max(s["date"] for s in get(a)["sessions"])
    hid = send(a, "admin/catalog/halls", name="Auditorium K", rows=6, columns=8)["id"]

    def make(time):
        body = dict(movieId=6, hallId=hid, time=time, date=day, price=3500)
        return send(a, "admin/catalog/sessions", **body)["id"], body

    sid, data = make("09:00")
    sid2, _ = make("14:00")
    sid3, _ = make("19:00")
    go(v, f"movie/6?session={sid}&seats=A1", ".picked")
    for i in range(2, 9):
        v.locator(f'[aria-label="Seat A{i}"]').click()
    expect(v.locator('[aria-label="Seat B1"]')).to_be_disabled()
    send(
        a,
        "admin/catalog/sessions/" + str(sid),
        "PUT",
        **dict(data, movieId=1, time="10:00", price=4800),
    )
    v.locator(".desktop-total button").click()
    expect(v.locator(".booking .error").first).to_contain_text("screening changed")
    assert not get(v)["bookings"]
    v.keyboard.press("Escape")
    print("Changed programme rejected, limit enforced")
    go(v, "tickets", ".my-tickets")
    go(v, f"movie/6?session={sid2}&seats=A1,A2", ".picked")
    v.locator(".desktop-total button").click()
    v.locator(".pay-dialog").wait_for()
    v.route(
        "**/api/state",
        lambda r: r.fulfill(status=503, json={"error": "Offline test"}),
        times=1,
    )
    v.locator(".pay-submit").click()
    expect(v.locator(".payment-result")).to_contain_text("Payment confirmed")
    expect(v.locator(".pay-submit")).to_have_count(0)
    assert get(v)["bookings"][-1]["status"] == "confirmed"
    v.locator(".verify-payment").click()
    v.locator(".ticket .pass-qr").wait_for()
    v.locator(".request-refund").click()
    v.locator(".refund-editor textarea").fill("Plans changed")
    sizes(v, "Customer refund form")
    v.locator(".refund-editor button").click()
    expect(v.locator(".request-open")).to_be_visible()
    go(a, "admin/bookings", ".request-banner")
    a.locator(".request-banner").click()
    expect(a.locator(".request-reason")).to_contain_text("Plans changed")
    sizes(a, "Refund queue")
    snap(a, "request")
    a.locator(".refund").click()
    a.locator(".p-confirmdialog-accept-button").click()
    expect(a.locator(".request-reason")).to_have_count(0)
    v.evaluate("window.dispatchEvent(new Event('focus'))")
    expect(v.locator(".ticket .pass-qr")).to_have_count(0)
    expect(v.locator(".ticket-note")).to_contain_text("Payment refunded")
    print(
        "Connection loss after successful payment, approval, revocation and automatic refresh OK"
    )
    go(v, f"movie/6?session={sid3}&seats=C3", ".picked")
    v.locator(".desktop-total button").click()
    v.locator(".pay-dialog").wait_for()

    def lose_reply(route):
        res = route.fetch()
        assert res.ok
        route.abort()

    v.route("**/pay", lose_reply, times=1)
    v.locator(".pay-submit").click()
    v.locator(".ticket .pass-qr").wait_for()
    assert len(get(v)["payments"]) == 3
    v.locator(".show-code").click()
    qr = v.locator(".ticket-code svg")
    expect(qr).to_be_visible()
    sizes(v, "Ticket with QR")
    snap(v, "qr")
    png = qr.screenshot()
    code = v.locator(".ticket-code code").inner_text()
    v.keyboard.press("Escape")
    go(a, "admin/checkin", ".scanner")
    sizes(a, "Ticket check")
    a.locator("input[type=file]").set_input_files(
        {"name": "qr.png", "mimeType": "image/png", "buffer": png}
    )
    expect(a.locator(".result.early")).to_be_visible()
    assert a.locator(".scanner input[type=text]").input_value() == code
    # Feed the actual rendered ticket to the camera code via a local canvas.
    a.evaluate(
        """async png => {
        const img=new Image();
        img.src="data:image/png;base64,"+png;
        await img.decode();
        const canvas=document.createElement("canvas");
        canvas.width=canvas.height=360;
        const ctx=canvas.getContext("2d");
        ctx.fillStyle="white";
        ctx.fillRect(0,0,360,360);
        ctx.drawImage(img,66,66);
        const mock=canvas.captureStream(12);
        window.qaStream=mock;
        window.qaTimer=setInterval(()=>ctx.drawImage(img,66,66),100);
        Object.defineProperty(navigator.mediaDevices,"getUserMedia",{value:async()=>mock});
    }""",
        base64.b64encode(png).decode(),
    )
    a.get_by_role("button", name="Next ticket").click()
    a.get_by_role("button", name="Use camera").click()
    expect(a.locator(".result.early")).to_be_visible()
    assert a.evaluate(
        "clearInterval(window.qaTimer);window.qaStream.getTracks()[0].readyState==='ended'"
    )
    print("Camera with simulated video stream stops after decoding the actual QR")
    sql(
        "UPDATE sessions SET starts_at=localtimestamp+interval '10 minutes' WHERE id=%s",
        sid3,
    )
    a.get_by_role("button", name="Check ticket", exact=True).click()
    expect(a.locator(".admit")).to_be_visible()
    snap(a, "check")
    a.locator(".admit").click()
    expect(a.locator(".result.admitted")).to_be_visible()
    a.get_by_role("button", name="Check ticket", exact=True).click()
    expect(a.locator(".result.used")).to_be_visible()
    assert get(v)["bookings"][-1]["checkedInAt"]
    print(
        "Lost payment response and decoding real ticket QR → early → admitted → already used OK"
    )
    go(a, "admin/news", ".shortcuts")
    a.locator(".shortcuts button").last.click()
    a.locator("#record-editor input").first.fill("Friday at Cinny")
    a.locator("#record-editor textarea").fill("New family screenings")
    a.locator(".editor button[type=submit]").click()
    expect(a.locator(".records")).to_contain_text("Friday at Cinny")
    a.locator('[aria-label="Edit story"]').first.click()
    a.locator("#record-editor input").first.fill("Saturday at Cinny")
    a.locator(".editor button[type=submit]").click()
    expect(a.locator(".records")).to_contain_text("Saturday at Cinny")
    go(v, "news", ".story")
    expect(v.locator(".story").first).to_contain_text("Saturday at Cinny")
    a.locator('[aria-label="Delete story"]').first.click()
    a.locator(".p-confirmdialog-accept-button").click()
    expect(a.locator(".records")).not_to_contain_text("Saturday at Cinny")
    sizes(a, "Admin news")
    go(a, "admin/sessions", ".manage-screening")
    a.locator(".admin-filters input").fill("Auditorium K")
    show = a.locator("tbody tr").filter(has_text="14:00").first
    show.locator(".manage-screening").click()
    a.get_by_role("button", name="Pause sales").click()
    expect(show).to_contain_text("Paused")
    show.locator(".manage-screening").click()
    a.get_by_role("button", name="Resume sales").click()
    expect(show).to_contain_text("Open")
    show.locator(".manage-screening").click()
    a.get_by_role("button", name="Cancel screening", exact=True).click()
    a.locator(".p-confirmdialog-accept-button").click()
    expect(show).to_have_count(0)
    print("Pause, resume, cancel screening OK")
    go(v, "profile", ".password-settings")
    v.locator(".password-settings button").click()
    for field, value in zip(
        v.locator(".password-editor input").all(),
        ["ViewerDemo42!", "FreshDemo58!", "FreshDemo58!"],
    ):
        field.fill(value)
    sizes(v, "Password editor")
    v.locator(".password-editor button").click()
    expect(v.locator(".password-settings .success")).to_be_visible()
    sql(
        "UPDATE sessions SET starts_at=localtimestamp-interval '6 hours' WHERE id=%s",
        sid3,
    )
    send(v, "movies/6/review", "PUT", rating=8, text="Original")
    # Another viewer's hold expires during review editing.
    send(a, "auth/logout")
    send(
        a,
        "auth/register",
        name="Other viewer",
        email="additional@example.test",
        password="ViewerDemo42!",
    )
    offer = next(s["offer"] for s in get(a)["sessions"] if s["id"] == sid)
    bid = send(a, "bookings", sessionId=sid, offer=offer, seats=["C1"])["id"]
    sql("UPDATE bookings SET created_at=now()-interval '595 seconds' WHERE id=%s", bid)
    go(v, "movie/6", ".discussion textarea")
    t = v.locator(".discussion textarea")
    expect(t).to_have_value("Original")
    with v.expect_response(lambda r: r.url.endswith("/api/state"), timeout=7500):
        t.fill("Keep this draft")
    expect(t).to_have_value("Keep this draft")
    print("Review draft retained after another hold expires OK")


if __name__ == "__main__":
    os.environ["CINEMA_PG_PORT"] = "55461"
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    with tempfile.TemporaryDirectory() as tmp, local_database(Path(tmp)) as dsn:
        initialize(dsn)
        srv = make_server("127.0.0.1", 0, create_app(dsn), threaded=True)
        Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                b = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
                pages = [
                    b.new_page(
                        viewport={"width": 1440, "height": 900}, reduced_motion="reduce"
                    )
                    for _ in range(2)
                ]
                errors = []
                for page in pages:
                    page.on("pageerror", lambda err: errors.append(str(err)))
                    page.set_default_timeout(6500)
                try:
                    check(*pages, dsn, f"http://127.0.0.1:{srv.server_port}")
                    assert not errors, errors
                finally:
                    print("Page errors:", errors)
                    b.close()
        finally:
            srv.shutdown()
