<script setup>
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { booking, screeningDates } from "../booking";
import {
  me,
  db,
  myBookings,
  admin,
  byId,
  upcoming,
  book,
  seats,
  reserved,
  genre,
} from "../store";
import { dateLabel, duration, money } from "../data";
import { useFeedback } from "../feedback";
import Poster from "./Poster.vue";
import DayPicker from "./DayPicker.vue";
import TimeSlots from "./TimeSlots.vue";

const { run } = useFeedback(),
  router = useRouter();
const {
  movieId,
  sessionId,
  chosen: requested,
  date: preferred,
  offer: previousOffer,
} = booking.value;
const movie = computed(() => byId("movies", movieId));
const shows = computed(() =>
  upcoming.value.filter((s) => s.movieId === movieId),
);
const dates = computed(() => screeningDates(shows.value));
const sid = ref(sessionId);
const session = computed(() => shows.value.find((s) => s.id === sid.value));
const date = ref(
  session.value?.date ||
    (dates.value.includes(preferred) ? preferred : dates.value[0]),
);
const hall = computed(
  () => session.value && byId("halls", session.value.hallId),
);
const rows = computed(() => (hall.value ? seats(hall.value) : []));
const taken = computed(() => reserved(sid.value));
const chosen = ref(
  rows.value
    .flat()
    .filter((x) => requested.includes(x) && !taken.value.includes(x)),
);
const changed = ref(chosen.value.length < requested.length);
const termsChanged = ref(false);
const remaining = computed(() =>
  Math.max(
    0,
    db.holdLimit -
      myBookings.value
        .filter((b) => b.sessionId === sid.value && b.status === "pending")
        .reduce((sum, b) => sum + b.seats.length, 0),
  ),
);
const limitReached = computed(() => chosen.value.length >= remaining.value);
const originalOffer = ref(previousOffer || session.value?.offer);
function rejectChange() {
  termsChanged.value = true;
  chosen.value = [];
  sid.value = null;
  originalOffer.value = null;
}
if (previousOffer && previousOffer !== session.value?.offer) rejectChange();
watch(
  () => session.value?.offer,
  (current) => {
    if (originalOffer.value && current !== originalOffer.value) rejectChange();
  },
);
const occupied = computed(() => new Set(taken.value));
const selectedSeats = computed(() => new Set(chosen.value));
const total = computed(() =>
  money(chosen.value.length * (session.value?.price || 0)),
);
watch(dates, (list) => {
  if (!list.includes(date.value)) date.value = list[0];
});
watch(taken, (list) => {
  const available = chosen.value.filter((label) => !list.includes(label));
  if (available.length < chosen.value.length) changed.value = true;
  chosen.value = available;
});
const enlarged = ref(false);
const sortedSeats = computed(() =>
  [...chosen.value].sort((a, b) => a.localeCompare(b, "en", { numeric: true })),
);
function select(show) {
  enlarged.value = false;
  termsChanged.value = false;
  originalOffer.value = show?.offer;
  sid.value = show?.id || null;
  chosen.value = [];
  changed.value = false;
}
function toggle(seat) {
  changed.value = false;
  chosen.value = chosen.value.includes(seat)
    ? chosen.value.filter((x) => x !== seat)
    : [...chosen.value, seat];
}
function close() {
  booking.value = null;
}
const submitting = ref(false);
async function submit() {
  if (submitting.value || admin.value) return;
  submitting.value = true;
  try {
    if (!chosen.value.length || !session.value) return;
    if (!me.value) {
      const next =
        "/movie/" +
        movieId +
        "?session=" +
        sid.value +
        "&seats=" +
        chosen.value.join(",") +
        "&offer=" +
        originalOffer.value;
      close();
      await router.push({ path: "/login", query: { next } });
    } else {
      let order;
      if (
        await run(async () => {
          order = await book(sid.value, chosen.value, originalOffer.value);
        })
      ) {
        close();
        await router.push({ path: "/tickets", query: { pay: order.id } });
      }
    }
  } finally {
    submitting.value = false;
  }
}
</script>
<template>
  <Dialog
    :visible="true"
    @update:visible="close"
    modal
    :draggable="false"
    aria-labelledby="booking-title"
    :closable="!submitting"
    :close-on-escape="!submitting"
    :dismissable-mask="!submitting"
    :class="['booking', { seating: !!session }]"
    :header="sid ? 'Choose your seats' : 'Choose a showtime'"
  >
    <template #header>
      <div class="booking-heading">
        <button
          v-if="sid"
          class="icon"
          aria-label="Change showtime"
          :disabled="submitting"
          @click="select(null)"
        >
          <i class="pi pi-arrow-left" />
        </button>
        <div>
          <div class="step-label">
            <span :class="{ current: !sid }">01 Showtime</span
            ><i class="pi pi-angle-right" /><span :class="{ current: sid }"
              >02 Seats</span
            >
          </div>
          <h2 id="booking-title">
            {{ sid ? "Choose your seats" : "Choose a showtime" }}
          </h2>
        </div>
      </div>
    </template>
    <template v-if="movie">
      <p v-if="termsChanged" class="error" role="alert">
        The screening changed or is no longer on sale. Check the new details and
        choose a showtime again.
      </p>
      <template v-if="!sid">
        <div class="show-info">
          <Poster :movie="movie" />
          <div>
            <h3>{{ movie.title }}</h3>
            <small
              >{{ genre(movie) }} · {{ duration(movie.duration) }} ·
              {{ movie.age }}</small
            >
          </div>
        </div>
        <template v-if="dates.length">
          <DayPicker v-model="date" :dates="dates" />
          <h3 class="date-selected">
            {{ dateLabel(date) }} <small>Almaty time</small>
          </h3>
          <TimeSlots
            :sessions="shows.filter((s) => s.date === date)"
            @select="select"
          />
        </template>
        <p v-else class="empty">No upcoming screenings scheduled.</p>
      </template>
      <div v-else-if="session && hall" class="seat-layout">
        <div class="auditorium">
          <div class="hall-caption">
            <div>
              <strong>{{ hall.name }}</strong> <span>· Hall {{ hall.id }}</span>
            </div>
            <button
              type="button"
              class="icon"
              @click="enlarged = !enlarged"
              :aria-label="enlarged ? 'Reset seat size' : 'Enlarge seats'"
              :aria-pressed="enlarged"
            >
              <i :class="'pi pi-search-' + (enlarged ? 'minus' : 'plus')" />
            </button>
          </div>
          <div class="screen">
            <svg
              viewBox="0 0 500 52"
              preserveAspectRatio="none"
              aria-hidden="true"
            >
              <defs>
                <linearGradient id="beam" x2="0" y2="1">
                  <stop stop-color="#9672ff" stop-opacity=".28" />
                  <stop offset="1" stop-color="#9470ff" stop-opacity="0" />
                </linearGradient>
              </defs>
              <path d="M4 24Q250 -12 496 24L470 52H30Z" fill="url(#beam)" />
              <path
                class="screen-edge"
                d="M4 24Q250 -12 496 24"
                fill="none"
                stroke-linecap="round"
                stroke-width="3"
              />
            </svg>
            <span>Screen</span>
          </div>
          <div
            class="seat-map"
            :class="{ enlarged }"
            role="group"
            aria-label="Seating chart"
          >
            <div class="seats" :style="{ '--columns': hall.columns }">
              <div class="seat-row" v-for="row in rows" :key="row[0]">
                <small aria-hidden="true">{{ row[0][0] }}</small>
                <template v-for="(label, j) in row" :key="label">
                  <span v-if="j === Math.ceil(row.length / 2)" class="aisle" />
                  <button
                    type="button"
                    :class="{
                      active: selectedSeats.has(label),
                      taken: occupied.has(label),
                    }"
                    :aria-pressed="selectedSeats.has(label)"
                    :aria-label="'Seat ' + label"
                    :title="
                      label +
                      (occupied.has(label)
                        ? ' · Occupied'
                        : ' · ' + money(session.price))
                    "
                    :disabled="
                      occupied.has(label) ||
                      admin ||
                      submitting ||
                      (limitReached && !selectedSeats.has(label))
                    "
                    @click="toggle(label)"
                  >
                    <svg
                      aria-hidden="true"
                      viewBox="0 0 40 38"
                      fill="currentColor"
                    >
                      <path
                        class="cushion"
                        d="M6 19V9Q6 2 13 2H27Q34 2 34 9V19H32A4 4 0 0 0 28 23V26H12V23A4 4 0 0 0 8 19Z"
                      />
                      <path
                        d="M2 24a4 4 0 0 1 8 0v4h20v-4a4 4 0 0 1 8 0v5a6 6 0 0 1-6 6H8a6 6 0 0 1-6-6Z"
                      />
                    </svg>
                    <span aria-hidden="true">{{ j + 1 }}</span>
                  </button>
                </template>
                <small aria-hidden="true">{{ row[0][0] }}</small>
              </div>
            </div>
          </div>
          <div class="legend">
            <span>Available</span><span>Selected</span><span>Occupied</span>
          </div>
        </div>
        <aside class="booking-summary">
          <h3>Booking Summary</h3>
          <div class="show-info">
            <Poster :movie="movie" />
            <div>
              <h3>{{ movie.title }}</h3>
              <small>{{ duration(movie.duration) }} · {{ movie.age }}</small>
            </div>
          </div>
          <dl>
            <div>
              <dt>Showtime</dt>
              <dd>{{ dateLabel(session.date) }} · {{ session.time }}</dd>
            </div>
            <div>
              <dt>Hall {{ hall.id }}</dt>
              <dd>{{ hall.name }}</dd>
            </div>
            <div>
              <dt>Seats</dt>
              <dd class="picked" aria-live="polite">
                {{ sortedSeats.join(", ") || "Choose seats" }}
              </dd>
            </div>
            <div>
              <dt>Tickets</dt>
              <dd>{{ chosen.length }} × {{ money(session.price) }}</dd>
            </div>
          </dl>
          <p
            v-if="!admin && (limitReached || remaining < db.holdLimit)"
            class="hold-limit"
            role="status"
          >
            Up to {{ db.holdLimit }} unpaid seats per screening.
            <template v-if="remaining < db.holdLimit"
              >You can select {{ remaining }} here.
              <RouterLink class="link" to="/tickets">Manage holds</RouterLink>
            </template>
          </p>
          <p v-if="changed" class="error" role="alert">
            A seat is no longer available. Please check your selection.
          </p>
          <p v-if="admin" class="preview-note">
            Preview only. Sign in as a viewer to book.
          </p>
          <div v-else class="checkout desktop-total">
            <div class="total-line" aria-live="polite">
              <span>Total</span><strong>{{ total }}</strong>
            </div>
            <Button
              :loading="submitting"
              :disabled="
                !chosen.length || chosen.length > remaining || submitting
              "
              icon="pi pi-ticket"
              :label="me ? 'Checkout' : 'Sign in to book'"
              @click="submit"
            />
            <small
              >Up to {{ db.holdLimit }} seats · 10 min hold or until
              showtime</small
            >
          </div>
        </aside>
      </div>
      <p class="empty" v-else>
        This showtime has ended.<button class="link" @click="select(null)">
          Choose another screening
        </button>
      </p>
    </template>
    <p v-else>Movie no longer available.</p>
    <template #footer v-if="session && hall && !admin">
      <div class="checkout mobile-total">
        <div aria-live="polite">
          <small
            >{{ chosen.length }}
            {{ chosen.length === 1 ? "ticket" : "tickets" }} · Total</small
          ><strong>{{ total }}</strong>
        </div>
        <Button
          :loading="submitting"
          :disabled="!chosen.length || chosen.length > remaining || submitting"
          :label="me ? 'Checkout' : 'Sign in to book'"
          @click="submit"
        />
      </div>
    </template>
  </Dialog>
</template>

<style scoped>
.hold-limit {
  font-size: 13px;
  color: var(--gold);
  padding-block: 8px;
}
</style>
