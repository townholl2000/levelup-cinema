<script setup>
import { ref, computed, nextTick, onUnmounted, watch } from "vue";
import { myBookings, byId, status, refresh } from "../store";
import { dateLabel, money } from "../data";
import Poster from "../components/Poster.vue";
import { useFeedback } from "../feedback";
import { useRoute, useRouter } from "vue-router";
import Textarea from "primevue/textarea";
import { start } from "../data";
import { db, serverNow, mutate, paymentChecks } from "../auth";
import { QrcodeSvg } from "qrcode.vue";
import Checkout from "../components/Checkout.vue";
const route = useRoute(),
  router = useRouter();
const clock = ref(serverNow());
const tick = setInterval(() => (clock.value = serverNow()), 1000);
onUnmounted(() => clearInterval(tick));
function remaining(b) {
  const seconds = Math.max(0, Math.ceil((b.expiresAt - clock.value) / 1000));
  return [Math.floor(seconds / 60), seconds % 60]
    .map((n) => String(n).padStart(2, "0"))
    .join(":");
}
const selected = computed(() =>
  tickets.value.find((t) => t.id === Number(route.query.pay)),
);
function dismiss() {
  router.replace("/tickets");
}
function paid() {
  filter.value = "all";
  dismiss();
}
watch(
  () => route.query.pay,
  (id) => {
    if (id) filter.value = "all";
  },
);
const { ask, run } = useFeedback(),
  filter = ref("all");
const tickets = computed(() =>
  myBookings.value
    .filter((b) => filter.value === "all" || b.status === filter.value)
    .map((b) => {
      const s = byId("sessions", b.sessionId);
      return {
        ...b,
        ended: b.endsAt <= clock.value,
        canRefund:
          b.status === "confirmed" &&
          b.method &&
          !b.checkedInAt &&
          !b.refundStatus &&
          start(s) > clock.value,
        validCode: b.ticketCode && !b.checkedInAt && b.endsAt > clock.value,
        verifying: paymentChecks.has(b.id),
        history: db.payments.filter((p) => p.bookingId === b.id),
        s,
        m: { ...byId("movies", s.movieId), title: b.movieTitle },
        h: { ...byId("halls", s.hallId), name: b.hallName },
      };
    }),
);
const printing = ref(null),
  updating = ref(false);
async function update() {
  updating.value = true;
  try {
    await run(refresh, "Bookings updated");
  } finally {
    updating.value = false;
  }
}
function clearPrint() {
  printing.value = null;
}
onUnmounted(() => window.removeEventListener("afterprint", clearPrint));
let syncing = false;
async function syncVisible() {
  if (
    document.hidden ||
    syncing ||
    updating.value ||
    selected.value?.status === "pending" ||
    printing.value !== null
  )
    return;
  syncing = true;
  try {
    await refresh();
  } catch {
    /* global notice includes Retry */
  } finally {
    syncing = false;
  }
}
const syncTimer = setInterval(syncVisible, 12000);
window.addEventListener("focus", syncVisible);
document.addEventListener("visibilitychange", syncVisible);
onUnmounted(() => {
  clearInterval(syncTimer);
  window.removeEventListener("focus", syncVisible);
  document.removeEventListener("visibilitychange", syncVisible);
});
const requesting = ref(null),
  reason = ref(""),
  submitting = ref(false),
  requestError = ref("");
const requestTicket = computed(() =>
  tickets.value.find((b) => b.id === requesting.value),
);
async function requestRefund() {
  if (submitting.value || !requestTicket.value?.canRefund) return;
  submitting.value = true;
  requestError.value = "";
  try {
    await mutate("bookings/" + requesting.value + "/refund-request", "POST", {
      reason: reason.value,
    });
    requesting.value = null;
    await run(() => {}, "Request sent to the cinema");
  } catch (e) {
    requestError.value = e.message;
  } finally {
    submitting.value = false;
  }
}
const codeId = ref(null);
const showCode = computed(() =>
  tickets.value.find((t) => t.id === codeId.value && t.validCode),
);
async function openCode(id) {
  if (updating.value) return;
  updating.value = true;
  try {
    await run(async () => {
      await refresh();
      clock.value = serverNow();
      if (!tickets.value.some((t) => t.id === id && t.validCode))
        throw Error("Ticket is no longer valid for entry.");
      codeId.value = id;
    });
  } finally {
    updating.value = false;
  }
}
async function printTicket(id) {
  if (updating.value) return;
  updating.value = true;
  try {
    await run(async () => {
      await refresh();
      clock.value = serverNow();
      if (!tickets.value.find((t) => t.id === id)?.validCode)
        throw Error("Ticket is no longer valid for entry.");
      printing.value = id;
      await nextTick();
      window.addEventListener("afterprint", clearPrint, { once: true });
      window.print();
    });
  } finally {
    updating.value = false;
  }
}
</script>
<template>
  <section
    class="wrap page narrow my-tickets"
    :class="{ printing: printing !== null }"
  >
    <Checkout
      v-if="selected?.status === 'pending'"
      :key="selected.id"
      :ticket="selected"
      :time="remaining(selected)"
      @close="dismiss"
      @paid="paid"
    />
    <Dialog
      :visible="requesting !== null"
      @update:visible="requesting = null"
      header="Request a refund"
      modal
      :draggable="false"
      :closable="!submitting"
      :close-on-escape="!submitting"
      class="account-dialog"
    >
      <form
        class="stack refund-editor"
        v-if="requestTicket?.canRefund"
        @submit.prevent="requestRefund"
      >
        <div class="refund-summary">
          <b>{{ requestTicket.m.title }}</b>
          <p>
            {{ dateLabel(requestTicket.s.date) }} · {{ requestTicket.s.time }} ·
            {{ requestTicket.seats.join(", ") }}
          </p>
          <strong>{{ money(requestTicket.total) }}</strong>
        </div>
        <p>
          The cinema will review your request before showtime. A refund releases
          all seats in this order. Entry is on hold during review.
        </p>
        <label
          >Reason (optional)<Textarea
            rows="3"
            v-model="reason"
            maxlength="500"
            placeholder="What changed?"
        /></label>
        <p class="error" v-if="requestError" role="alert">{{ requestError }}</p>
        <Button
          type="submit"
          label="Send request"
          icon="pi pi-send"
          :loading="submitting"
          :disabled="submitting"
        />
      </form>
      <p v-else>This order can no longer be refunded.</p>
    </Dialog>
    <Dialog
      :visible="!!showCode"
      @update:visible="codeId = null"
      modal
      header="Ticket code"
      class="account-dialog"
      :draggable="false"
    >
      <div v-if="showCode" class="ticket-code">
        <QrcodeSvg
          :value="showCode.ticketCode"
          :size="228"
          :margin="4"
          level="M"
        />
        <b>{{ showCode.m.title }} · {{ showCode.s.time }}</b>
        <span
          >Single entry · {{ showCode.seats.length }}
          {{ showCode.seats.length === 1 ? "guest" : "guests" }}</span
        >
        <code>{{ showCode.ticketCode }}</code>
      </div>
    </Dialog>
    <div class="split title-row">
      <h1>My Tickets</h1>
      <Button
        label="Refresh"
        icon="pi pi-refresh"
        outlined
        :loading="updating"
        @click="update"
      />
    </div>
    <div class="chips" aria-label="Booking status" role="group">
      <button
        v-for="v in ['all', 'pending', 'confirmed', 'cancelled']"
        :key="v"
        :class="{ active: filter === v }"
        :aria-pressed="filter === v"
        @click="filter = v"
      >
        {{ v }}
      </button>
    </div>
    <div class="empty" v-if="!tickets.length">
      <i class="pi pi-ticket" />
      <h2>
        {{
          filter === "all" ? "No bookings yet" : "No " + filter + " bookings"
        }}
      </h2>
      <p v-if="filter === 'all'">
        Your seat holds and confirmed tickets will appear here.
      </p>
      <RouterLink to="/movies" class="btn"
        >Browse movies<i class="pi pi-arrow-right"
      /></RouterLink>
    </div>
    <article
      class="ticket"
      v-for="b in tickets"
      :key="b.id"
      :class="{
        'to-print': printing === b.id,
        voided: b.status === 'cancelled',
      }"
    >
      <div class="ticket-main">
        <RouterLink class="cover" :to="'/movie/' + b.m.id"
          ><Poster :movie="b.m"
        /></RouterLink>
        <div class="grow">
          <div class="split">
            <div class="issuer"><i class="pi pi-ticket" />Cinny</div>
            <span class="pill" :class="b.status">{{ b.status }}</span>
          </div>
          <h2>
            <RouterLink :to="'/movie/' + b.m.id">{{ b.m.title }}</RouterLink>
          </h2>
          <dl>
            <div>
              <dt>Date</dt>
              <dd>{{ dateLabel(b.s.date) }} {{ b.s.date.slice(0, 4) }}</dd>
            </div>
            <div>
              <dt>Time</dt>
              <dd>{{ b.s.time }}</dd>
            </div>
            <div>
              <dt>Hall {{ b.h.id }}</dt>
              <dd>{{ b.h.name }}</dd>
            </div>
            <div>
              <dt>{{ b.seats.length === 1 ? "Seat" : "Seats" }}</dt>
              <dd>{{ b.seats.join(", ") }}</dd>
            </div>
          </dl>
        </div>
      </div>
      <div class="stub">
        <QrcodeSvg
          v-if="b.validCode"
          :value="b.ticketCode"
          :size="108"
          :margin="4"
          level="M"
          class="pass-qr"
          aria-label="Ticket QR code"
        />
        <button
          v-if="b.status === 'pending'"
          :disabled="remaining(b) === '00:00'"
          class="btn resume"
          @click="router.replace({ path: '/tickets', query: { pay: b.id } })"
        >
          {{ b.verifying ? "Check payment" : "Pay · " + remaining(b) }}
        </button>
        <div class="reference">#CN-{{ b.id }}</div>
        <div>
          <small
            >{{ b.seats.length }}
            {{ b.seats.length === 1 ? "ticket" : "tickets" }} · Total</small
          ><strong>{{ money(b.total) }}</strong>
        </div>
        <button
          class="cancel-action"
          v-if="b.status === 'pending' && !b.verifying"
          @click="
            ask(
              'Release all seats for booking #CN-' + b.id + '?',
              () => status(b.id, 'cancelled'),
              'Cancel booking',
            )
          "
        >
          Cancel booking
        </button>
        <button
          class="btn"
          v-else-if="b.validCode"
          :disabled="updating"
          @click="printTicket(b.id)"
        >
          <i class="pi pi-print" />Print ticket
        </button>
      </div>
      <div v-if="b.validCode" class="ticket-actions">
        <button
          class="link show-code"
          :disabled="updating"
          @click="openCode(b.id)"
        >
          <i class="pi pi-qrcode" /> Show ticket code
        </button>
        <button
          class="link request-refund"
          v-if="b.canRefund"
          @click="
            reason = '';
            requestError = '';
            requesting = b.id;
          "
        >
          <i class="pi pi-replay" /> Request refund
        </button>
        <span
          v-if="b.refundStatus === 'requested' && start(b.s) > clock"
          class="request-open"
          >Refund requested · Entry on hold</span
        >
        <span v-else-if="b.refundStatus === 'declined'"
          >Refund declined · Ticket remains valid</span
        >
        <span
          v-else-if="
            b.refundStatus === 'expired' || b.refundStatus === 'requested'
          "
          >Refund window closed</span
        >
      </div>
      <div class="ticket-note">
        <template v-if="b.verifying"
          ><i class="pi pi-refresh" /> Refresh to verify your payment.</template
        >
        <template v-else-if="b.status === 'pending'"
          ><i class="pi pi-clock" />Complete payment before the timer
          ends.</template
        >
        <template v-else-if="b.status === 'cancelled'"
          ><i class="pi pi-times-circle" />{{
            b.method
              ? "Payment refunded."
              : b.expired
                ? "Hold expired."
                : "Booking cancelled."
          }}
          Seats released.</template
        >
        <template v-else-if="b.checkedInAt"
          ><i class="pi pi-check-circle" />Checked in · {{ b.checkedInAt }} ·
          All seats admitted</template
        >
        <template v-else-if="b.ended"
          ><i class="pi pi-history" />Past screening · Entry closed</template
        >
        <template v-else
          ><i class="pi pi-info-circle" />Cinny · Almaty · Demo ticket. Entry
          opens 30 minutes before showtime.</template
        >
      </div>
      <details v-if="b.history.length" class="history">
        <summary>Transaction history · {{ b.method }}</summary>
        <div v-for="p in b.history" :key="p.id">
          <b>{{ p.kind === "refund" ? "Refund" : "Payment" }} · TX-{{ p.id }}</b
          ><span>{{ p.createdAt }}</span
          ><strong>{{ money(p.amount) }}</strong>
        </div>
      </details>
    </article>
  </section>
</template>
<style scoped>
.ticket-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  grid-column: 1/-1;
  border-top: 1px solid var(--line);
  padding: 15px 24px;
  gap: 12px 24px;
  font-size: 13px;
}
.ticket-actions span {
  color: var(--muted);
}
.ticket-actions .request-open {
  color: var(--gold);
}
.refund-editor p {
  font-size: 14px;
  color: var(--copy);
}
.refund-summary {
  background: var(--tint);
  border-radius: 14px;
  padding: 18px;
}
.refund-summary strong {
  display: block;
  font-size: 22px;
  margin-top: 10px;
  color: var(--accent);
}
.ticket-code {
  display: grid;
  justify-items: center;
  text-align: center;
  gap: 12px;
}
.ticket-code svg {
  max-width: 100%;
  height: auto;
  border-radius: 14px;
}
.ticket-code code {
  font-size: 13px;
  user-select: all;
  background: var(--soft);
  border-radius: 10px;
  overflow-wrap: anywhere;
  padding: 12px;
}
.ticket-code span {
  font-size: 13px;
  color: var(--muted);
}
@media print {
  .ticket-actions {
    display: none !important;
  }
}
.pass-qr {
  background: #fff;
  border-radius: 12px;
  flex: none;
}
.history {
  grid-column: 1/-1;
  padding: 14px 24px;
  font-size: 13px;
  border-top: 1px solid var(--line);
}
.history summary {
  cursor: pointer;
  color: var(--accent);
  font-weight: 700;
}
.history div {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 14px;
  align-items: center;
  padding: 9px 0 0;
}
.history span {
  color: var(--muted);
}
.history strong {
  margin-left: auto;
}
@media print {
  .history {
    display: none;
  }
}
@media screen and (max-width: 760px) {
  .stub:has(.pass-qr) {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    gap: 6px 18px;
    align-items: center;
  }
  .stub .pass-qr {
    grid-column: 1;
    grid-row: 1/4;
    align-self: center;
  }
  .stub:has(.pass-qr) button {
    justify-self: start;
  }
  .stub:has(.resume) {
    display: grid;
    grid-template-columns: auto auto;
    gap: 10px;
  }
  .stub:has(.resume) .reference,
  .stub:has(.resume) > div {
    grid-column: 1/-1;
  }
  .stub:has(.resume) > div:not(.reference) {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .stub .resume {
    order: 1;
  }
  .stub .cancel-action {
    order: 2;
  }
  .history {
    padding: 14px 18px;
  }
}

.title-row {
  margin-bottom: 24px;
}
.my-tickets .chips {
  margin-bottom: 28px;
}
.ticket {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 238px;
  isolation: isolate;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--lg);
  margin: 22px 0;
  overflow: hidden;
  break-inside: avoid;
  animation: rise var(--in);
  box-shadow: var(--float);
}
.ticket-main,
.stub,
.ticket-note,
.issuer {
  display: flex;
  align-items: center;
}
.ticket-main {
  padding: 24px;
  gap: 26px;
  background: linear-gradient(105deg, var(--tint), transparent 54%);
}
.cover {
  flex-shrink: 0;
  width: 128px;
  border-radius: 12px;
  overflow: hidden;
}
.cover .poster {
  border-radius: 0;
}
.voided .poster {
  filter: grayscale(0.85);
  opacity: 0.7;
}
.issuer {
  color: var(--accent);
  font-weight: 800;
  letter-spacing: 0.12em;
  font-size: 11px;
  text-transform: uppercase;
  gap: 9px;
}
.issuer i {
  font-size: 17px;
  transform: rotate(-16deg);
}
.ticket h2 {
  margin: 18px 0 24px;
}
.ticket-main a:hover {
  color: var(--accent);
}
.ticket-main dl {
  display: flex;
  flex-wrap: wrap;
  gap: 14px 32px;
}
.ticket-main dt {
  font-size: 12px;
  color: var(--muted);
}
.ticket-main dd {
  font-weight: 750;
  margin-top: 3px;
  overflow-wrap: anywhere;
}
.stub {
  background: var(--panel);
  flex-direction: column;
  justify-content: space-between;
  text-align: center;
  gap: 14px;
  padding: 24px;
  position: relative;
  border-left: 2px dashed var(--strong);
}
.stub:before,
.stub:after {
  content: "";
  display: block;
  position: absolute;
  border-radius: 50%;
  background: var(--bg);
  width: 24px;
  height: 24px;
  left: -13px;
  top: -13px;
  border: 1px solid var(--line);
}
.stub:after {
  top: auto;
  bottom: -13px;
  background: var(--soft);
}
.reference {
  font-size: 14px;
  letter-spacing: 0.12em;
  line-height: 1.5;
  color: var(--accent);
  font-weight: 800;
}
.stub strong {
  display: block;
  font-size: 26px;
  letter-spacing: -0.04em;
}
.stub button {
  font-size: 14px;
  min-height: 42px;
  width: 100%;
  padding-inline: 16px;
}
.cancel-action {
  color: var(--red);
  border: 1px solid var(--line);
  border-radius: 12px;
  font-weight: 700;
}
.cancel-action:hover {
  background: color-mix(in srgb, var(--red) 10%, transparent);
}
.ticket-note {
  grid-column: 1/-1;
  padding: 12px 24px;
  color: var(--muted);
  font-size: 13px;
  background: var(--soft);
  gap: 10px;
}
.ticket-note i {
  color: var(--muted);
}
@media screen and (max-width: 900px) {
  .ticket {
    grid-template-columns: minmax(0, 1fr) 208px;
  }
  .ticket-main {
    gap: 16px;
    padding: 18px;
  }
  .cover {
    width: 105px;
  }
  .ticket-main dl {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 10px 20px;
  }
  .ticket-main h2 {
    margin: 10px 0;
  }
}
@media screen and (max-width: 760px) {
  .ticket {
    grid-template-columns: minmax(0, 1fr);
  }
  .stub {
    border-left: none;
    border-top: 2px dashed var(--strong);
    flex-direction: row;
    flex-wrap: wrap;
    gap: 6px;
    padding: 14px 18px;
    text-align: left;
  }
  .stub:after {
    top: -13px;
    bottom: auto;
    right: -13px;
    left: auto;
    background: var(--bg);
  }
  .stub strong {
    font-size: 21px;
  }
  .stub button {
    width: auto;
    min-height: 40px;
    font-size: 13px;
  }
  .ticket-main {
    align-items: flex-start;
  }
  .reference {
    width: 100%;
    font-size: 12px;
  }
}
@media screen and (max-width: 545px) {
  .my-tickets .chips {
    display: grid;
    grid-template-columns: repeat(4, auto);
    gap: 6px;
  }
  .chips button {
    font-size: 12px;
    padding-inline: 6px;
    min-height: 40px;
  }
  .ticket-main {
    padding: 16px;
    gap: 14px;
  }
  .ticket-main dl {
    grid-template-columns: auto minmax(0, 1fr);
    font-size: 13px;
    gap: 8px 12px;
  }
  .ticket-main dt {
    font-size: 11px;
  }
  .ticket-main dd {
    margin-top: 0;
  }
  .ticket-main h2 {
    font-size: 19px;
  }
  .cover {
    width: 24%;
  }
  .issuer {
    font-size: 10px;
    letter-spacing: 0;
    gap: 6px;
  }
  .issuer i {
    font-size: 13px;
  }
  .ticket-main .split {
    gap: 5px;
  }
  .pill {
    font-size: 11px;
    padding: 4px 8px;
    gap: 4px;
  }
  .ticket-note {
    font-size: 12px;
    padding: 12px 16px;
  }
  .title-row h1 {
    font-size: 30px;
  }
  .title-row .p-button {
    font-size: 13px;
    min-height: 42px;
  }
}
@media screen and (max-width: 400px) {
  .issuer {
    display: none;
  }
  .stub button {
    padding-inline: 12px;
  }
  .stub strong {
    font-size: 19px;
  }
}
@media print {
  :global(body > :not(#app)),
  :global(#app > :not(main)),
  .my-tickets > :not(.ticket),
  .printing .ticket:not(.to-print),
  .ticket button {
    display: none !important;
  }
  :global(main) {
    padding-top: 0;
    min-height: 0;
  }
  :global(html),
  :global(body) {
    background: white !important;
    color: black !important;
  }
  .my-tickets {
    --bg: #fff;
    --panel: white;
    --soft: white;
    --surface: #fff;
    --line: #bbb;
    --strong: #aaa;
    --fg: #111;
    --muted: #444;
    --accent: #222;
    --tint: #fff;
    color: #111;
    width: 100%;
    padding: 0;
    animation: none;
    color-scheme: light;
  }
  .ticket {
    grid-template-columns: minmax(0, 1fr) 155px;
    box-shadow: none;
    animation: none;
  }
  .cover {
    width: 76px;
  }
  .ticket-main {
    padding: 18px;
    gap: 14px;
  }
  .ticket .pill {
    color: #222;
    border: 1px solid #bbb;
  }
  .ticket-note {
    border-top: 1px solid #ccc;
  }
  .ticket h2 {
    font-size: 23px;
  }
  .stub {
    padding: 16px;
    justify-content: center;
  }
  .stub strong {
    font-size: 19px;
  }
  .stub:before,
  .stub:after {
    display: none;
  }
}
</style>
