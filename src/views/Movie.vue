<script setup>
import { computed, ref, watch, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  me,
  myBookings,
  now,
  admin,
  byId,
  upcoming,
  review,
  filmReviews,
  average,
  remove,
  day,
} from "../store";
import { dateLabel, art } from "../data";
import { startBooking, screeningDates, seatsLeft } from "../booking";
import TimeSlots from "../components/TimeSlots.vue";
import DayPicker from "../components/DayPicker.vue";
import { useFeedback } from "../feedback";
import Meta from "../components/Meta.vue";
import Poster from "../components/Poster.vue";
import Textarea from "primevue/textarea";
const route = useRoute(),
  router = useRouter(),
  { run, ask } = useFeedback();
const id = Number(route.params.id),
  movie = computed(() => byId("movies", id));
const sessions = computed(() => upcoming.value.filter((s) => s.movieId === id));
const wide = computed(() => movie.value && art(movie.value.art + "-bg"));
const backdrop = computed(() => wide.value || art(movie.value?.art));
const nearest = computed(() => sessions.value.find((s) => seatsLeft(s) > 0));
const author = (r) => byId("users", r.userId)?.name || "Viewer";
const saving = ref(false);
async function publish() {
  if (saving.value || !canReview.value) return;
  saving.value = true;
  try {
    const body = text.value,
      score = rating.value;
    if (await run(() => review(id, score, body), "Review saved")) {
      draftBase = [body.trim(), score];
      text.value = draftBase[0];
    }
  } finally {
    saving.value = false;
  }
}
const dates = computed(() => screeningDates(sessions.value));
const selected = ref(route.query.date || "");
watch(
  dates,
  (list) => {
    if (!list.includes(selected.value)) selected.value = list[0];
  },
  { immediate: true },
);
onMounted(async () => {
  const show = sessions.value.find((s) => s.id === Number(route.query.session));
  if (!route.query.book && !route.query.session) return;
  if (show) selected.value = show.date;
  const offer = route.query.offer;
  const requested = String(route.query.seats || "")
    .split(",")
    .filter(Boolean);
  await router.replace({
    path: route.path,
    query: selected.value ? { date: selected.value } : {},
  });
  startBooking(id, show?.id, requested, selected.value, offer);
});
const reviews = computed(() => filmReviews(id));
const own = computed(() =>
  reviews.value.find((r) => r.userId === me.value?.id),
);
const text = ref(""),
  rating = ref(null);
const canReview = computed(() =>
  myBookings.value.some(
    (b) =>
      b.status === "confirmed" &&
      b.endsAt <= now.value &&
      byId("sessions", b.sessionId)?.movieId === id,
  ),
);
let draftBase = ["", null];
watch(
  [() => me.value?.id, own],
  ([uid, r], [prev]) => {
    if (
      uid === prev &&
      (text.value !== draftBase[0] || rating.value !== draftBase[1])
    )
      return;
    draftBase = [r?.text || "", r?.rating || null];
    [text.value, rating.value] = draftBase;
  },
  { immediate: true },
);
</script>
<template>
  <div v-if="movie" class="movie-page">
    <section class="film-hero">
      <div class="scene">
        <img
          v-if="backdrop"
          :class="['backdrop', wide ? movie.art : 'alternate']"
          :src="backdrop"
          alt=""
        />
      </div>
      <div class="wrap">
        <RouterLink class="back" to="/movies"
          ><i class="pi pi-arrow-left" />All Movies</RouterLink
        >
        <div class="details">
          <Poster :movie="movie" />
          <div class="film-info">
            <div class="eyebrow">
              {{
                movie.release > day
                  ? "From " + dateLabel(movie.release)
                  : sessions.length
                    ? "Now Showing"
                    : "Movie Details"
              }}
            </div>
            <h1>{{ movie.title }}</h1>
            <Meta :movie="movie" />
            <p>{{ movie.description }}</p>
            <div class="director">
              <span>Directed by</span> {{ movie.director }}
            </div>
          </div>
        </div>
      </div>
    </section>
    <div class="wrap film-body">
      <section id="times">
        <div class="split">
          <h2>Showtimes</h2>
          <button
            v-if="nearest"
            class="link next-show"
            @click="startBooking(id, nearest.id)"
          >
            <i class="pi pi-clock" />Next available ·
            {{ nearest.date === day ? "Today" : dateLabel(nearest.date) }} at
            {{ nearest.time }}<i class="pi pi-arrow-right" />
          </button>
        </div>
        <template v-if="dates.length">
          <DayPicker :dates="dates" v-model="selected" />
          <TimeSlots
            :sessions="sessions.filter((s) => s.date === selected)"
            @select="(s) => startBooking(id, s.id)"
          />
        </template>
        <p v-else class="no-shows">
          No upcoming screenings scheduled.
          <RouterLink class="link" to="/showtimes"
            >View all showtimes</RouterLink
          >
        </p>
      </section>
      <section class="reviews">
        <div class="reviews-intro">
          <h2>
            Audience Reviews <small>{{ reviews.length }}</small>
          </h2>
          <div v-if="reviews.length" class="mean">
            <i class="pi pi-star-fill" />{{ average(reviews) }}
            <small>/ 10</small>
          </div>
          <p v-if="!me">
            <RouterLink
              class="link"
              :to="{ path: '/login', query: { next: route.path } }"
              >Sign in</RouterLink
            >
            to write a review.
          </p>
        </div>
        <div class="discussion">
          <p v-if="me && !admin && !canReview" class="review-rule box">
            <i class="pi pi-ticket" /> You can review this movie after your
            confirmed screening ends.
          </p>
          <form
            class="box stack"
            v-if="me && !admin && canReview"
            @submit.prevent="publish"
          >
            <Textarea
              v-model="text"
              :disabled="saving"
              rows="3"
              required
              maxlength="1000"
              placeholder="What did you think?"
              aria-label="Your review"
            />
            <div class="split">
              <Select
                v-model="rating"
                :disabled="saving"
                :options="[10, 9, 8, 7, 6, 5, 4, 3, 2, 1]"
                placeholder="Score / 10"
                aria-label="Score"
              />
              <Button
                type="submit"
                :disabled="saving || !rating || !text.trim()"
                :loading="saving"
                :label="own ? 'Update review' : 'Post review'"
              />
            </div>
          </form>
          <article class="review" v-for="r in reviews" :key="r.id">
            <div class="row">
              <span class="avatar">{{ author(r)[0].toUpperCase() }}</span>
              <div class="grow">
                <b>{{ author(r) }}</b><small
                  >{{ dateLabel(r.createdAt) }}
                  {{ r.createdAt.slice(0, 4) }}</small
                >
              </div>
              <b class="rating"
                ><i class="pi pi-star-fill" /> {{ r.rating
                }}<small>/10</small></b
              >
            </div>
            <p>{{ r.text }}</p>
            <button
              v-if="own?.id === r.id || admin"
              class="danger"
              @click="ask('Remove this review?', () => remove('reviews', r.id))"
            >
              <i class="pi pi-trash" />Delete review
            </button>
          </article>
          <p v-if="!reviews.length" class="first">No reviews yet.</p>
        </div>
      </section>
    </div>
  </div>
  <section v-else class="wrap empty">
    <i class="pi pi-video" />
    <h1>Movie not found</h1>
    <RouterLink class="link" to="/movies">All Movies</RouterLink>
  </section>
</template>
<style scoped>
.review-rule {
  padding: 18px 20px;
  color: var(--copy);
  background: var(--surface);
  margin-bottom: 18px;
}
.review-rule i {
  color: var(--accent);
  margin-right: 6px;
}
.film-hero {
  padding-top: calc(var(--nav) + 24px);
  padding-bottom: 46px;
}
.film-hero .alternate {
  filter: blur(18px);
  opacity: 0.68;
  transform: scale(1.05);
}
.film-hero .backdrop.interstellar {
  left: 22%;
  width: 112%;
  object-position: 50% 9%;
}
.film-hero .scene:after {
  background:
    linear-gradient(0deg, var(--bg), transparent 32%),
    linear-gradient(
      90deg,
      var(--bg),
      color-mix(in srgb, var(--bg) 84%, transparent) 47%,
      color-mix(in srgb, var(--bg) 58%, transparent) 63%,
      transparent 82%
    ),
    linear-gradient(var(--bg), transparent 30%);
}
.back {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-size: 14px;
  font-weight: 700;
}
.back:hover {
  color: var(--accent);
}
.back i {
  font-size: 14px;
}
.details {
  display: grid;
  grid-template-columns: clamp(200px, 17.5vw, 285px) minmax(0, 1fr);
  gap: clamp(32px, 4vw, 72px);
  align-items: center;
  margin-top: 28px;
}
.details .poster {
  box-shadow: var(--shade);
  border: 1px solid var(--line);
}
.film-info {
  max-width: min(42vw, 690px);
}
.film-info h1 {
  margin: 14px 0 18px;
  font-size: clamp(38px, 4.25vw, 74px);
  line-height: 1.07;
}
.film-info p {
  margin-bottom: 20px;
  max-width: 35em;
}
.director {
  font-weight: 700;
  overflow-wrap: anywhere;
}
.director span {
  font-weight: 500;
  margin-right: 6px;
  color: var(--copy);
}
.film-body {
  padding: 12px 0 80px;
}
.no-shows {
  margin-top: 18px;
}
#times :deep(.calendar-track button) {
  flex-basis: calc((100% - 90px) / 11);
  min-width: 86px;
}
#times :deep(.calendar-strip) {
  margin: 26px 0;
}
.reviews {
  margin-top: 56px;
  padding-top: 44px;
  border-top: 1px solid var(--line);
  display: grid;
  grid-template-columns: minmax(240px, 1fr) minmax(0, 2fr);
  gap: 40px;
}
.reviews-intro h2 small {
  font-size: 18px;
  letter-spacing: 0;
  margin-left: 5px;
  vertical-align: middle;
}
.mean {
  display: flex;
  align-items: baseline;
  gap: 8px;
  font-size: 30px;
  font-weight: 800;
  margin-top: 14px;
}
.mean .pi {
  align-self: center;
  font-size: 22px;
}
.mean small {
  font-size: 16px;
}
.reviews-intro p,
.first {
  margin-top: 14px;
}
.discussion {
  max-width: 900px;
}
.discussion form {
  padding: 20px;
}
.discussion textarea,
.discussion .p-select {
  background: var(--bg);
}
.review {
  padding: 24px 0;
}
.review:first-child {
  padding-top: 0;
}
.review + .review {
  border-top: 1px solid var(--line);
}
.review .row {
  gap: 12px;
}
.review .grow {
  overflow-wrap: anywhere;
}
.review .grow small {
  display: block;
  margin-top: 2px;
}
.review p {
  white-space: pre-wrap;
  color: var(--copy);
  margin: 12px 0 0 52px;
}
.rating {
  display: flex;
  align-items: center;
  gap: 4px;
}
.rating i {
  font-size: 13px;
}
.review .danger {
  margin: 15px 0 0 52px;
  font-size: 13px;
}
@media (max-width: 1050px) {
  .film-info {
    max-width: 560px;
  }
  .details {
    grid-template-columns: 180px minmax(0, 1fr);
  }
  .film-hero .scene .backdrop {
    opacity: 0.48;
  }
  .reviews {
    gap: 24px;
  }
}
@media (max-width: 760px) {
  .film-hero {
    padding-block: calc(var(--nav) + 18px) 28px;
  }
  .film-hero .scene .backdrop {
    opacity: 0.5;
    left: 0;
    width: 100%;
    height: 78%;
  }
  .film-hero .scene:after {
    background:
      linear-gradient(0deg, var(--bg) 26%, transparent 85%),
      linear-gradient(90deg, var(--bg), transparent),
      linear-gradient(var(--bg), transparent 30%);
  }
  .details {
    grid-template-columns: clamp(100px, 27vw, 166px) minmax(0, 1fr);
    gap: 16px;
    align-items: center;
    margin-top: 24px;
  }
  .film-info {
    display: contents;
  }
  .details .poster {
    grid-row: 1/4;
    align-self: start;
    border-radius: 12px;
  }
  .film-info p,
  .director {
    grid-column: 1/-1;
    font-size: 14px;
    margin: 0;
  }
  .film-info p {
    max-width: none;
    margin-top: 3px;
  }
  .film-info h1 {
    font-size: clamp(26px, 7.3vw, 40px);
    margin: 0;
  }
  .eyebrow {
    align-self: end;
    font-size: 10px;
    letter-spacing: 0.12em;
  }
  .meta {
    align-self: start;
    font-size: 12px;
    gap: 8px;
  }
  .meta :deep(span) {
    gap: 6px;
  }
  .meta :deep(span:before) {
    width: 3px;
    height: 3px;
  }
  .film-body {
    padding-bottom: 48px;
  }
  #times :deep(.calendar-strip) {
    margin: 18px 0;
  }
  #times :deep(.calendar-track button) {
    flex-basis: calc((100% - 12px) / 3);
    min-width: 72px;
  }
  .reviews {
    grid-template-columns: minmax(0, 1fr);
    margin-top: 36px;
    padding-top: 30px;
  }
  .reviews-intro {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 12px;
  }
  .reviews-intro p,
  .mean {
    margin: 0;
  }
  .mean {
    font-size: 21px;
  }
  .mean .pi {
    font-size: 17px;
  }
  .discussion form {
    padding: 12px;
    gap: 12px;
  }
  .review p,
  .review .danger {
    margin-left: 0;
  }
  .discussion .p-button {
    font-size: 13px;
    padding-inline: 12px;
  }
}
</style>
