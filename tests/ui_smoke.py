"""End-to-end checks against dist, Flask and a disposable local PostgreSQL.

Run after npm run build. Install Playwright separately, as described in LOCAL.md.
All writes are scoped to a fresh database in a temporary directory.
"""

import logging
import os
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from server.app import create_app
from server.database import connect, initialize, local_database

SCREENS = [
    (1920, 1080),
    (1440, 900),
    (1366, 768),
    (1280, 800),
    (768, 1024),
    (390, 844),
    (360, 760),
]
problems = []


def page_for(browser, width=1440, height=900):
    page = browser.new_page(
        viewport={"width": width, "height": height}, reduced_motion="reduce"
    )
    page.set_default_timeout(8000)
    page.on("pageerror", lambda err: problems.append((page.url, str(err))))
    page.on(
        "response",
        lambda r: problems.append((r.url, r.status)) if r.status >= 400 else None,
    )
    return page


def click(page, css):
    page.locator(css).first.click()


def choose(page, css, label):
    click(page, css)
    page.get_by_role("option", name=label, exact=True).click()


def go(page, path, css):
    page.goto(base + "/#" + path)
    page.locator(css).first.wait_for()


def fit(page):
    page.wait_for_function(
        "size => innerWidth === size.width && innerHeight === size.height",
        arg=page.viewport_size,
    )
    page.evaluate("document.fonts.ready")
    page.evaluate(
        "new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r())))"
    )
    overflow = page.evaluate("""() => {
      let issues = []
      if(document.documentElement.scrollWidth>innerWidth+1)issues.push('document')
      for(const el of document.querySelectorAll('.p-dialog,.p-dialog-content,.workspace,.seat-layout,.movie-page,.wrap:not(.catalogue),.ticket-main,.show-info,.screen,.quick-book,.metric,.controls,.actions,.booking-summary,.p-dialog-footer,.stack,.film-info,.bar,.seat-map:not(.enlarged)')){
        if (el.clientWidth>0 && el.scrollWidth>el.clientWidth+2) issues.push([el.className,el.scrollWidth,el.clientWidth])
      }
      for(const i of document.images)if(i.complete && !i.naturalWidth && i.getAttribute('src')) issues.push(i.currentSrc)
      return issues
    }""")
    assert not overflow, (page.url, page.viewport_size, overflow)


def sizes(page, label):
    for theme in ("dark", "light"):
        is_dark = page.locator("html").evaluate("el=>el.classList.contains('app-dark')")
        if (theme == "dark") != is_dark:
            click(page, '[aria-label="Toggle theme"]')
        for width, height in SCREENS:
            page.set_viewport_size({"width": width, "height": height})
            fit(page)
            if label in ("home", "catalogue"):
                n = page.locator(".grid").evaluate(
                    'el=>getComputedStyle(el).gridTemplateColumns.split(" ").length'
                )
                assert n in (
                    [5, 6] if width >= 1280 else [3, 4] if width == 768 else [2]
                )
    click(page, '[aria-label="Toggle theme"]')
    page.set_viewport_size({"width": 1440, "height": 900})
    print("Both themes, seven widths:", label, flush=True)


def login(page, admin=False):
    go(page, "/login", ".auth")
    page.locator("input[type=email]").fill(
        "admin@cinny.test" if admin else "viewer@cinny.test"
    )
    page.locator("input[type=password]").fill(
        "CinemaDemo42!" if admin else "ViewerDemo42!"
    )
    click(page, ".auth button[type=submit]")
    page.locator(".metrics" if admin else ".hero").wait_for()


def browse(page):
    go(page, "/", ".hero")
    sizes(page, "home")
    page.locator(".hero .circle").first.focus()
    page.keyboard.press("ArrowRight")
    expect(page.locator(".hero h1")).to_contain_text("Spider-Man")
    page.keyboard.press("ArrowLeft")
    expect(page.locator(".hero h1")).to_have_text("Interstellar")
    click(page, '[aria-label="Next film"]')
    expect(page.locator(".hero h1")).to_contain_text("Spider-Man")
    click(page, '[aria-label="Previous film"]')
    click(page, ".frames button:nth-child(4)")
    expect(page.locator(".hero h1")).to_have_text("Blade Runner 2049")
    click(page, ".ticks button:nth-child(3)")
    expect(page.locator(".hero h1")).to_have_text("The Batman")
    click(page, ".hero .glass")
    expect(page.locator(".film-info h1")).to_have_text("The Batman")
    sizes(page, "movie details")
    click(page, ".next-show")
    page.locator(".seat-row").first.wait_for()
    click(page, '[aria-label="Change showtime"]')
    page.keyboard.press("Escape")
    page.locator(".p-dialog").wait_for(state="hidden")
    click(page, ".bar .brand")
    click(page, ".tabs button:last-child")
    expect(page.locator(".film h3")).to_have_text("Soul")
    click(page, ".section-head .link")
    expect(page.locator(".film h3")).to_have_text("Soul")
    click(page, ".segment button:first-child")
    expect(page.locator(".film")).to_have_count(11)
    sizes(page, "catalogue")
    click(page, '[aria-label="Search movies"]')
    expect(page.locator("#catalog-search")).to_be_focused()
    page.locator("#catalog-search").fill("no match today")
    click(page, ".catalogue .empty .btn")
    page.locator("#catalog-search").fill("Nolan")
    expect(page.locator(".film")).to_have_count(3)
    click(page, ".search .icon")
    page.get_by_role("button", name="Animation", exact=True).click()
    expect(page.locator(".film")).to_have_count(4)
    click(page, ".results button")
    choose(page, ".catalogue .filters .p-select:last-child", "Top rated")
    expect(page.locator(".film h3").first).to_have_text("Interstellar")
    click(page, ".catalogue .filters .p-select:first-child")
    date = page.get_by_role("option").nth(1)
    day = date.inner_text()
    date.click()
    click(page, ".quick-book")
    selected = page.locator(".calendar-track [aria-pressed=true]")
    expect(selected).to_have_attribute("aria-label", day)
    page.keyboard.press("Escape")
    click(page, '.bar nav a[href="#/showtimes"]')
    page.locator(".programme-row").first.wait_for()
    sizes(page, "showtimes")
    click(page, '[aria-label="Later dates"]')
    expect(page.locator('[aria-label="Earlier dates"]')).to_be_enabled()
    click(page, '[aria-label="Earlier dates"]')
    click(page, ".periods button:last-child")
    choose(page, ".toolbar .p-select", "IMAX")
    page.locator(".programme-title input").fill("missing title")
    click(page, ".programme .empty button")
    expect(page.locator(".programme-row").first).to_be_visible()
    click(page, ".programme-row .slot:enabled")
    page.locator(".seat-row").first.wait_for()
    page.keyboard.press("Escape")
    click(page, '.bar nav a[href="#/news"]')
    page.locator(".story").first.wait_for()
    sizes(page, "news")
    choose(page, ".news .p-select", "Oldest first")
    expect(page.locator(".story h2").first).to_contain_text("Spider-Verse")
    click(page, ".story .btn")
    page.locator(".film-info").wait_for()
    click(page, ".bar .brand")
    click(page, ".stories a:nth-child(2)")
    expect(page.locator(".lead h2")).to_contain_text("Interstellar")
    page.set_viewport_size({"width": 390, "height": 844})
    click(page, ".burger")
    click(page, '.bar nav a[href="#/tickets"]')
    page.locator(".auth").wait_for()
    sizes(page, "login")
    click(page, ".alternate-action a")
    page.locator("input[autocomplete=name]").wait_for()
    sizes(page, "register")
    print("Public navigation, filters, dates and guest redirect OK", flush=True)


def seat_checks(page):
    for w, h in SCREENS:
        page.set_viewport_size({"width": w, "height": h})
        page.wait_for_function("""() => {
           const map = document.querySelector('.seat-map')
           const layout = document.querySelector('.seat-layout')
           if (!map || !layout) return false
           return innerWidth>850 ? layout.clientWidth>700 : layout.clientWidth>=Math.min(innerWidth-64,495)
        }""")
        fit(page)
        cta = page.locator(".checkout button:visible")
        expect(cta).to_have_count(1)
        if w < 800:
            page.locator(".booking .p-dialog-content").evaluate(
                "e=>e.scrollTop=e.scrollHeight"
            )
            assert cta.bounding_box()["y"] + cta.bounding_box()["height"] <= h
    page.set_viewport_size({"width": 390, "height": 844})


def booking_flow(page, admin, other):
    go(page, "/", ".hero")
    page.set_viewport_size({"width": 390, "height": 844})
    click(page, ".hero .actions button")
    click(page, ".calendar-track button:nth-child(2)")
    click(page, ".booking button.slot:enabled")
    click(page, '[aria-label="Enlarge seats"]')
    click(page, '[aria-label="Reset seat size"]')
    seat = page.locator(".seat-row button:enabled").first
    seat.click()
    seat.click()
    expect(page.locator(".checkout button:visible")).to_be_disabled()
    click(page, '[aria-label="Seat A1"]')
    click(page, '[aria-label="Seat A2"]')
    total = page.locator(".mobile-total strong").inner_text()
    assert int(total.split()[0].replace(",", "")) > 0
    seat_checks(page)
    click(page, ".mobile-total button")
    page.locator("input[type=password]").wait_for()
    click(page, '[aria-label="Toggle theme"]')
    click(page, ".alternate-action a")
    page.locator("input[autocomplete=name]").fill("Cinema Tester")
    page.locator("input[type=email]").fill("test@cinny.test")
    pw = page.locator('input[autocomplete="new-password"]')
    pw.fill("Testing1234!")
    click(page, ".password .icon")
    expect(pw).to_have_attribute("type", "text")
    click(page, ".password .icon")
    click(page, ".auth button[type=submit]")
    expect(page.locator(".picked")).to_have_text("A1, A2")
    expect(page.locator(".mobile-total strong")).to_have_text(total)
    page.locator(".booking.p-dialog-enter-active").wait_for(state="detached")
    seat_checks(page)
    print("Both themes, seven widths: seat picker and booking summary", flush=True)

    # A second viewer selects the same seat before the first viewer submits.
    login(other)
    click(other, ".hero .actions button")
    click(other, ".calendar-track button:nth-child(2)")
    click(other, ".booking button.slot:enabled")
    click(other, '[aria-label="Seat A1"]')
    click(other, '[aria-label="Seat A5"]')
    click(page, ".mobile-total button")
    expect(page.locator(".ticket .pill")).to_have_text("pending")
    with other.expect_response(base + "/api/bookings") as conflict:
        click(other, ".desktop-total button")
    assert conflict.value.status == 409
    problems.remove((conflict.value.url, 409))
    expect(other.locator(".booking-summary .error")).to_contain_text(
        "no longer available"
    )
    expect(other.locator('[aria-label="Seat A1"]')).to_be_disabled()
    expect(other.locator(".picked")).to_have_text("A5")
    other.context.close()
    print("Seat conflict handled. The remaining seat stays selected.", flush=True)
    reference = page.locator(".ticket .reference").inner_text()
    expect(page.locator(".ticket .stub strong")).to_have_text(total)
    page.locator(".pay-dialog").wait_for()
    for w, h in SCREENS:
        page.set_viewport_size({"width": w, "height": h})
        fit(page)
        expect(page.locator(".pay-submit")).to_be_in_viewport()
    page.keyboard.press("Escape")
    sizes(page, "pending ticket")
    login(admin, True)
    expect(admin.locator("canvas")).to_have_count(2)
    sizes(admin, "dashboard")
    sold = int(admin.locator(".metrics h2").nth(1).inner_text())
    click(admin, '.rail a[href="#/admin/bookings"]')
    admin.locator(".admin-filters input").fill(reference)
    expect(admin.locator(".records tbody tr")).to_have_count(1)
    expect(admin.locator(".pill.pending")).to_have_count(1)
    click(page, ".resume")
    expect(page.locator(".pay-dialog .demo svg")).to_be_visible()
    page.get_by_text("Bank Card", exact=True).click()
    page.get_by_text("Apple Pay", exact=True).click()
    click(page, ".pay-submit")
    expect(page.locator(".ticket .confirmed")).to_have_count(1)
    expect(page.locator(".ticket .pass-qr")).to_be_visible()
    click(page, ".history summary")
    expect(page.locator(".history")).to_contain_text("Payment")
    click(admin, ".shortcuts button")
    expect(admin.locator(".pill.confirmed")).to_have_count(1)
    click(admin, '.rail a[href="#/admin/dashboard"]')
    expect(admin.locator(".metrics h2").nth(1)).to_have_text(str(sold + 2))
    choose(admin, ".scopes .p-select:first-child", "Today")
    choose(admin, ".scopes .p-select:nth-child(2)", "Interstellar")
    expect(admin.locator(".records tbody tr")).to_have_count(1)
    click(admin, ".scopes .p-button")
    admin.locator(".scopes .p-button:enabled").wait_for()
    click(page, ".title-row button")
    expect(page.locator(".ticket .pill")).to_have_text("confirmed")
    click(page, '.bar nav a[href="#/showtimes"]')
    click(page, ".programme .calendar-track button:nth-child(3)")
    click(page, ".programme-row button.slot:enabled")
    click(page, ".seat-row button:enabled")
    click(page, ".desktop-total button")
    expect(page.locator(".ticket")).to_have_count(2)
    page.locator(".pay-dialog").wait_for()
    page.keyboard.press("Escape")
    click(page, ".cancel-action")
    click(page, ".p-confirmdialog-accept-button")
    expect(page.locator(".ticket .cancelled")).to_have_count(1)
    page.get_by_role("button", name="cancelled", exact=True).click()
    expect(page.locator(".ticket")).to_have_count(1)
    page.get_by_role("button", name="all", exact=True).click()
    sizes(page, "confirmed and cancelled tickets")
    page.evaluate("window.print=()=>window.didPrint=true")
    click(page, ".ticket .btn")
    page.wait_for_function("window.didPrint === true")
    assert page.evaluate("window.didPrint")
    page.emulate_media(media="print")
    expect(page.locator(".ticket:visible")).to_have_count(1)
    assert len(page.pdf(format="A4")) > 1000
    page.emulate_media(media="screen")
    page.evaluate("window.dispatchEvent(new Event('afterprint'))")
    print(
        "Registration, restoration, booking, confirmation, totals, print and cancellation OK",
        flush=True,
    )
    click(admin, '.rail a[href="#/admin/bookings"]')
    admin.locator(".admin-filters input").fill(reference)
    qr = next(
        t["ticketCode"]
        for t in page.request.get(base + "/api/state").json()["bookings"]
        if t["status"] == "confirmed"
    )
    admin.locator(".admin-filters input").fill(qr)
    expect(admin.locator(".records tbody tr")).to_have_count(1)
    click(admin, ".refund")
    click(admin, ".p-confirmdialog-accept-button")
    expect(admin.locator(".records .empty")).to_be_visible()
    admin.locator(".admin-filters input").fill(reference)
    expect(admin.locator(".records")).to_contain_text("Refunded")
    click(admin, '.rail a[href="#/admin/payments"]')
    expect(admin.locator(".records tbody tr")).to_have_count(2)
    sizes(admin, "admin payments")
    choose(admin, ".admin-filters .p-select", "Refund")
    expect(admin.locator(".records tbody tr")).to_have_count(1)
    click(page, ".title-row button")
    expect(page.locator(".ticket .pass-qr")).to_have_count(0)
    expect(page.locator(".ticket .cancelled")).to_have_count(2)
    print("Payment, QR, history, refund and revocation OK")
    click(page, ".ticket h2 a")
    expect(page.locator(".review-rule")).to_be_visible()
    expect(page.locator(".discussion textarea")).to_have_count(0)
    # In this disposable DB, assign an existing completed visit to the viewer.
    mid = int(page.url.split("/movie/")[1].split("?")[0])
    with closing(connect(dsn)) as conn, conn, conn.cursor() as cur:
        cur.execute(
            """UPDATE bookings SET user_id=(SELECT id FROM users WHERE email='test@cinny.test')
                    WHERE id=(SELECT id FROM ticket_details WHERE movie_id=%s AND status='confirmed'
                              AND ends_at<localtimestamp ORDER BY id LIMIT 1)""",
            (mid,),
        )
        assert cur.rowcount == 1
    page.reload()
    page.locator(".discussion textarea").fill("A fine evening.")
    choose(page, ".discussion .p-select", "9")
    click(page, ".discussion button[type=submit]")
    expect(page.locator(".review p").first).to_have_text("A fine evening.")
    page.locator(".discussion textarea").fill("Excellent sound.")
    click(page, ".discussion button[type=submit]")
    expect(page.locator(".review p").first).to_have_text("Excellent sound.")
    click(page, ".bar .account")
    page.locator(".profile-card").wait_for()
    sizes(page, "profile")
    page.locator("input[autocomplete=name]").fill("New Tester")
    click(page, ".auth button[type=submit]")
    expect(page.locator(".identity h2")).to_have_text("New Tester")
    go(page, "/admin", ".hero")
    click(page, ".bar .account")
    click(page, ".profile-card button")
    page.locator(".hero .actions button").wait_for()
    expect(page.locator(".bar .sign")).to_be_visible()
    print("Review, profile, restricted route and sign out OK", flush=True)


def management(page):
    login(page, True)

    def tab(key):
        click(page, '.rail a[href="#/admin/' + key + '"]')
        page.locator(".list-" + key + " tbody .cell").first.wait_for()
        sizes(page, "admin " + key)

    def save():
        click(page, ".editor button[type=submit]")
        page.locator(".editor").wait_for(state="hidden")

    def remove(item):
        click(page, '[aria-label="Delete ' + item + '"]')
        click(page, ".p-confirmdialog-accept-button")
        page.locator(".p-confirmdialog").wait_for(state="hidden")

    def search(text):
        page.locator(".admin-filters input").fill(text)

    def create():
        click(page, ".shortcuts button:last-child")
        page.locator(".editor").wait_for()

    def edit(item):
        click(page, '[aria-label="Edit ' + item + '"]')
        page.locator(".editor").wait_for()

    def field(name):
        return page.locator(".editor label").filter(has_text=name).locator("input")

    tab("genres")
    create()
    field("Name").fill("Short")
    save()
    edit("genre")
    field("Name").fill("Test genre")
    save()
    search("Test genre")
    expect(page.locator(".records tbody tr")).to_have_count(1)
    remove("genre")
    expect(page.locator(".records .empty")).to_be_visible()
    click(page, ".records .empty button")
    tab("halls")
    create()
    field("Hall name").fill("Test hall")
    field("Rows").fill("20")
    field("Seats per row").fill("20")
    save()
    edit("hall")
    field("Hall name").fill("Large hall")
    save()
    tab("movies")
    click(page, ".records .p-paginator-next")
    expect(page.locator(".records tbody tr")).to_have_count(1)
    click(page, ".records .p-paginator-prev")
    click(page, ".records th:first-child")
    expect(page.locator(".records th:first-child")).to_have_attribute(
        "aria-sort", "ascending"
    )
    choose(page, ".admin-filters .p-select:last-child", "Animation")
    expect(page.locator(".records tbody tr")).to_have_count(4)
    create()
    for w, h in SCREENS:
        page.set_viewport_size({"width": w, "height": h})
        fit(page)
        box = page.locator(".editor button[type=submit]").bounding_box()
        assert box["y"] + box["height"] <= h
    page.set_viewport_size({"width": 1440, "height": 900})
    field("Title").fill("Test feature")
    field("Director").fill("Cinema Tester")
    choose(page, ".editor .p-select", "Drama")
    page.locator(".editor textarea").fill("Testing a new screening.")
    page.locator(".editor input[type=file]").set_input_files(ROOT / "src/art/flow.jpg")
    page.locator(".editor img").wait_for()
    save()
    search("Test feature")
    edit("movie")
    field("Title").fill("Test film")
    save()
    tab("sessions")
    create()
    choose(page, ".editor .p-select", "Test film")
    choose(page, ".editor label:nth-child(2) .p-select", "Large hall")
    field("Price").fill("1234")
    save()
    search("Test film")
    edit("session")
    field("Price").fill("4321")
    save()
    search("Test film")
    expect(page.locator(".records")).to_contain_text("4,321")
    print("Admin create and edit OK", flush=True)
    click(page, ".return")
    click(page, '[aria-label="Search movies"]')
    page.locator("#catalog-search").fill("Test film")
    click(page, ".film .quick-book")
    click(page, ".booking .slot")
    expect(page.locator(".seat-row button")).to_have_count(400)
    expect(page.locator(".seat-row button").last).to_be_disabled()
    expect(page.locator(".preview-note")).to_be_visible()
    page.keyboard.press("Escape")
    click(page, '.bar nav a[href="#/admin"]')
    tab("sessions")
    search("Test film")
    remove("session")
    expect(page.locator(".records .empty")).to_be_visible()
    tab("movies")
    search("Test film")
    remove("movie")
    expect(page.locator(".records .empty")).to_be_visible()
    tab("halls")
    search("Large hall")
    remove("hall")
    expect(page.locator(".records .empty")).to_be_visible()
    tab("users")
    search("viewer@cinny.test")
    click(page, ".records .link")
    click(page, ".p-confirmdialog-accept-button")
    expect(page.locator(".records .pill.disabled")).to_be_visible()
    click(page, ".records .link")
    click(page, ".p-confirmdialog-accept-button")
    expect(page.locator(".records .pill.active")).to_be_visible()
    tab("reviews")
    before = page.locator(".records tbody tr").count()
    remove("review")
    expect(page.locator(".records tbody tr")).to_have_count(before - 1)
    tab("bookings")
    choose(page, ".admin-filters .p-select", "Pending")
    expect(page.locator(".records .approve")).to_have_count(0)
    click(page, ".shortcuts button")
    page.set_viewport_size({"width": 360, "height": 760})
    choose(page, ".admin-switch", "Dashboard")
    page.locator(".metrics").wait_for()
    print(
        "Admin filtering, pagination, catalog CRUD, preview, users and reviews OK",
        flush=True,
    )


if __name__ == "__main__":
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    os.environ["CINEMA_PG_PORT"] = "55449"
    with tempfile.TemporaryDirectory() as tmp, local_database(Path(tmp)) as dsn:
        initialize(dsn)
        server = make_server("127.0.0.1", 0, create_app(dsn), threaded=True)
        base = f"http://127.0.0.1:{server.server_port}"
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
                try:
                    if "browse" in sys.argv or len(sys.argv) == 1:
                        browse(page_for(browser))
                    if "booking" in sys.argv or len(sys.argv) == 1:
                        booking_flow(
                            page_for(browser), page_for(browser), page_for(browser)
                        )
                    if "admin" in sys.argv or len(sys.argv) == 1:
                        management(page_for(browser))
                finally:
                    browser.close()
                    if problems:
                        print(problems)
                assert not problems, problems
        finally:
            server.shutdown()
            thread.join(3)
