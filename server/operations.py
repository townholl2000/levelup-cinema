"""Workflows sharing a screening lock with checkout and seat selection."""

import re

from flask import g


def register_operations(api, require, one, lock_show):
    def eligible(bid, owner=False):
        lock_show(bid)
        row = one(
            """SELECT b.id FROM bookings b JOIN sessions s ON s.id=b.session_id
               JOIN payments p ON p.booking_id=b.id AND p.kind='payment'
               WHERE b.id=%s AND b.status='confirmed' AND b.checked_in_at IS NULL
                 AND s.sales<>'cancelled' AND s.starts_at>clock_timestamp()::timestamp
                 AND (%s OR b.user_id=%s) FOR UPDATE OF b""",
            (bid, not owner, g.user["id"]),
        )
        require(row, "Only unused, paid tickets can be refunded before showtime.", 409)

    @api("bookings/<int:bid>/refund-request", "POST", "customer")
    def request_refund(bid):
        reason = g.data.get("reason", "")
        require(
            isinstance(reason, str) and len(reason) <= 500, "Use up to 500 characters."
        )
        eligible(bid, owner=True)
        row = one(
            """INSERT INTO refund_requests (booking_id, reason) VALUES (%s,%s)
               ON CONFLICT DO NOTHING RETURNING status""",
            (bid, reason.strip()),
        )
        require(row, "A refund request already exists.", 409)
        return row

    @api("bookings/<int:bid>/decline", "POST", "admin")
    def decline(bid):
        eligible(bid)
        row = one(
            """UPDATE refund_requests SET status='declined',handled_at=clock_timestamp(),handled_by=%s
               WHERE booking_id=%s AND status='requested' RETURNING status""",
            (g.user["id"], bid),
        )
        require(row, "No open request for this order.", 409)
        return row

    def refund_orders(ids):
        # Only actual demo payments generate refund ledger entries. Historical seed
        # confirmations have no payment and must never create a fictitious refund.
        g.cur.execute(
            """INSERT INTO payments(booking_id,kind,method,amount,actor_id)
               SELECT booking_id,'refund',method,amount,%s FROM payments
               WHERE booking_id=ANY(%s) AND kind='payment'
               RETURNING id,amount,kind""",
            (g.user["id"], ids),
        )
        ledger = g.cur.fetchall()
        g.cur.execute(
            """UPDATE refund_requests SET status='approved',handled_at=clock_timestamp(),handled_by=%s
               WHERE booking_id=ANY(%s) AND status='requested'""",
            (g.user["id"], ids),
        )
        return ledger

    @api("bookings/<int:bid>/refund", "POST", "admin")
    def refund(bid):
        eligible(bid)
        result = one(
            """UPDATE bookings b SET status='cancelled',ticket_code=NULL
               FROM sessions s WHERE s.id=b.session_id AND b.id=%s
               AND s.starts_at>clock_timestamp()::timestamp RETURNING b.id""",
            (bid,),
        )
        require(result, "The screening has started.", 409)
        return refund_orders([bid])[0]

    @api("admin/sessions/<int:sid>/sales", "PATCH", "admin")
    def sales(sid):
        action = g.data.get("sales")
        require(action in ("paused", "open", "cancelled"), "Choose a sales status.")
        g.cur.execute("SELECT pg_advisory_xact_lock(715104)")
        show = one("SELECT id FROM sessions WHERE id=%s FOR UPDATE", (sid,))
        require(show, "Screening not found.", 404)
        changed = one(
            """UPDATE sessions SET sales=%s WHERE id=%s AND sales<>'cancelled'
               AND sales<>%s AND starts_at>clock_timestamp()::timestamp RETURNING id,sales""",
            (action, sid, action),
        )
        require(changed, "Sales status changed or this screening is over.", 409)
        if action == "cancelled":
            g.cur.execute(
                """UPDATE bookings b SET status='cancelled',ticket_code=NULL
                   FROM booking_state v WHERE b.id=v.id AND v.session_id=%s
                   AND v.status IN ('pending','confirmed') RETURNING b.id""",
                (sid,),
            )
            ids = [r["id"] for r in g.cur.fetchall()]
            changed["cancelledOrders"] = len(ids)
            changed["refunds"] = len(refund_orders(ids)) if ids else 0
        return changed

    def ticket(admit):
        code = g.data.get("code")
        require(
            isinstance(code, str)
            and re.fullmatch(
                r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}", code.strip()
            ),
            "Use the full code from a Cinny ticket.",
        )
        code = code.strip()
        if admit:
            # Always recheck after obtaining the same lock used by refunds.
            show = one(
                """SELECT s.id FROM sessions s JOIN bookings b ON b.session_id=s.id
                          WHERE b.ticket_code=%s FOR UPDATE OF s""",
                (code,),
            )
            require(show, "Ticket not found or revoked.", 404)
        row = one(
            """SELECT d.id,d.movie_title AS title,d.hall_name AS hall,o.seats,
                      to_char(d.starts_at,'YYYY-MM-DD HH24:MI') AS screening,
                      to_char(d.starts_at - interval '30 minutes','YYYY-MM-DD HH24:MI') AS opens,
                      CASE WHEN d.checked_in_at IS NOT NULL THEN 'used'
                           WHEN d.ends_at<=clock_timestamp()::timestamp THEN 'ended'
                           WHEN d.request_status='requested' THEN 'refund'
                           WHEN d.starts_at>clock_timestamp()::timestamp + interval '30 minutes' THEN 'early'
                           ELSE 'valid' END AS status
               FROM ticket_details d JOIN orders o ON d.id=o.id
               WHERE d.ticket_code=%s AND d.status='confirmed' AND d.sales<>'cancelled'""",
            (code,),
        )
        require(row, "Ticket not found or revoked.", 404)
        if admit:
            require(
                row["status"] == "valid",
                "This ticket cannot be admitted. Check it again.",
                409,
            )
            result = one(
                """UPDATE bookings b SET checked_in_at=clock_timestamp(),checked_in_by=%s
                   FROM sessions s WHERE b.id=%s AND b.ticket_code=%s AND b.status='confirmed'
                   AND b.checked_in_at IS NULL AND b.session_id=s.id
                   AND s.starts_at+b.runtime*interval '1 minute'>clock_timestamp()::timestamp
                   RETURNING b.id""",
                (g.user["id"], row["id"], code),
            )
            require(result, "Ticket already used or expired.", 409)
            row["status"] = "admitted"
        return row

    @api("admin/tickets/verify", "POST", "admin")
    def verify():
        return ticket(False)

    @api("admin/tickets/check-in", "POST", "admin")
    def check_in():
        return ticket(True)
