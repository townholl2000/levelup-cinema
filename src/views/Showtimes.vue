<script setup>
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { db, byId, day, upcoming, genre } from "../store";
import { dateLabel, duration } from "../data";
import { screeningDates, startBooking } from "../booking";
import DayPicker from "../components/DayPicker.vue";
import TimeSlots from "../components/TimeSlots.vue";
import Poster from "../components/Poster.vue";
const route = useRoute(),
  router = useRouter();
const windows = [
  { label: "All times", first: 0, last: 24 },
  { label: "Morning", first: 0, last: 12 },
  { label: "Afternoon", first: 12, last: 18 },
  { label: "Evening", first: 18, last: 24 },
];
const dates = computed(() => screeningDates(upcoming.value));
const selected = ref(route.query.date);
const hall = ref(byId("halls", route.query.hall)?.id || null);
const period = ref(
  windows.find((item) => item.label === route.query.time) || windows[0],
);
const query = ref(
  typeof route.query.title === "string" ? route.query.title : "",
);
watch(
  dates,
  (list) => {
    if (!list.includes(selected.value)) selected.value = list[0];
  },
  { immediate: true },
);
watch([selected, hall, period, query], () => {
  const next = {};
  if (selected.value) next.date = selected.value;
  if (hall.value) next.hall = String(hall.value);
  if (period.value.label !== "All times") next.time = period.value.label;
  if (query.value.trim()) next.title = query.value.trim();
  router.replace({ path: "/showtimes", query: next });
});
const results = computed(() => {
  const groups = new Map();
  const phrase = query.value.trim().toLowerCase();
  for (const s of upcoming.value) {
    if (s.date !== selected.value || (hall.value && s.hallId !== hall.value))
      continue;
    const hour = parseInt(s.time, 10);
    if (hour < period.value.first || hour >= period.value.last) continue;
    const film = byId("movies", s.movieId);
    if (!film || !film.title.toLowerCase().includes(phrase)) continue;
    if (!groups.has(film.id)) groups.set(film.id, { film, slots: [] });
    groups.get(film.id).slots.push(s);
  }
  return Array.from(groups.values());
});
const count = computed(() =>
  results.value.reduce((n, item) => n + item.slots.length, 0),
);
function reset() {
  query.value = "";
  hall.value = null;
  period.value = windows[0];
}
</script>
<template>
  <section class="page wrap programme">
    <div class="split programme-title">
      <div>
        <h1>Showtimes</h1>
        <p class="zone">
          <i class="pi pi-map-marker" /> LevelUp Cinema · Almaty time
        </p>
      </div>
      <div class="search">
        <i class="pi pi-search" aria-hidden="true" /><InputText
          v-model="query"
          aria-label="Find a movie"
          placeholder="Find a movie"
          maxlength="120"
        />
      </div>
    </div>
    <template v-if="dates.length">
      <DayPicker v-model="selected" :dates="dates" />
      <div class="split toolbar">
        <div role="group" aria-label="Time of day" class="chips periods">
          <button
            v-for="option in windows"
            :key="option.label"
            @click="period = option"
            :class="{ active: period.label === option.label }"
            :aria-pressed="period.label === option.label"
          >
            {{ option.label }}
          </button>
        </div>
        <Select
          v-model="hall"
          :options="db.halls"
          optionLabel="name"
          optionValue="id"
          placeholder="All halls"
          showClear
          aria-label="Filter by hall"
        />
      </div>
      <div class="split program-count">
        <span aria-live="polite"
          >{{ count }} {{ count === 1 ? "screening" : "screenings" }} ·
          {{ selected === day ? "Today" : dateLabel(selected) }}</span
        >
        <button
          v-if="query || hall || period.label !== 'All times'"
          class="link"
          @click="reset"
        >
          Reset filters
        </button>
      </div>
      <article
        v-for="{ film, slots } in results"
        class="programme-row"
        :key="film.id + selected"
      >
        <RouterLink
          :to="{ path: '/movie/' + film.id, query: { date: selected } }"
          class="movie-link"
        >
          <Poster :movie="film"
            ><span class="mini-age">{{ film.age }}</span></Poster
          >
          <div>
            <h2>{{ film.title }}</h2>
            <p>{{ genre(film) }} · {{ duration(film.duration) }}</p>
            <span
              ><i class="pi pi-star-fill" aria-hidden="true" />
              {{ film.rating.toFixed(1) }}</span
            >
          </div>
        </RouterLink>
        <TimeSlots
          :sessions="slots"
          @select="(s) => startBooking(film.id, s.id)"
        />
      </article>
      <div v-if="!count" class="empty">
        <i aria-hidden="true" class="pi pi-calendar" />
        <h2>No matching showtimes</h2>
        <p>Try another day or time.</p>
        <button class="link" @click="reset">Clear filters</button>
      </div>
    </template>
    <div v-else class="empty">
      <h2>No upcoming screenings</h2>
      <RouterLink class="link" to="/movies">Browse movies</RouterLink>
    </div>
  </section>
</template>
<style scoped>
.zone {
  font-size: 14px;
  margin-top: 10px;
  color: var(--muted);
}
.zone .pi {
  font-size: 13px;
  color: var(--accent);
  margin-right: 4px;
}
.movie-link .mini-age {
  position: absolute;
  bottom: 6px;
  left: 6px;
  background: #09090fbf;
  color: white;
  border-radius: 6px;
  font-size: 11px;
  padding: 2px 5px;
}
.programme-title .search :deep(input) {
  min-height: 50px;
}
.programme .toolbar {
  margin-top: 24px;
}
.programme .periods button {
  border-radius: 12px;
}
@media (max-width: 760px) {
  .programme .toolbar {
    margin-top: 12px;
  }
  .zone {
    font-size: 12px;
  }
}

.programme {
  max-width: 1380px;
}
.programme-title h1 {
  margin: 0;
}
.programme-title {
  margin-bottom: 32px;
}
.programme-title .search {
  max-width: 410px;
}
.programme .periods {
  margin: 0;
}
.periods button {
  text-transform: none;
}
.toolbar {
  padding-block: 6px;
}
.toolbar .p-select {
  min-width: 172px;
  font-size: 14px;
  min-height: 40px;
}
.program-count {
  color: var(--muted);
  font-size: 14px;
  margin: 25px 0 13px;
}
.programme-row {
  border-top: 1px solid var(--line);
  animation: rise var(--in);
  display: grid;
  grid-template-columns: minmax(0, 0.95fr) minmax(395px, 1fr);
  align-items: center;
  gap: clamp(18px, 3vw, 50px);
  padding: 22px 0;
}
.programme-row :deep(.times) {
  justify-content: flex-end;
}
.programme-row :deep(.slot) {
  width: clamp(182px, 18vw, 228px);
}
.movie-link {
  display: flex;
  align-items: center;
  gap: 22px;
  min-width: 0;
}
.movie-link .poster {
  width: 88px;
  border-radius: 12px;
  flex-shrink: 0;
}
.movie-link :deep(.poster strong) {
  font-size: 13px;
}
.movie-link h2 {
  font-size: clamp(19px, 1.72vw, 24px);
}
.movie-link:hover h2 {
  color: var(--accent);
}
.movie-link p {
  margin: 7px 0;
  font-size: 14px;
}
.movie-link span {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-weight: 800;
  font-size: 14px;
}
@media (max-width: 900px) {
  .movie-link {
    gap: 15px;
  }
  .movie-link .poster {
    width: 62px;
  }
  .movie-link p {
    font-size: 13px;
  }
  .programme-row {
    grid-template-columns: minmax(0, 1fr) 376px;
  }
}
@media (max-width: 760px) {
  .programme-title {
    margin-bottom: 20px;
  }
  .programme-row {
    grid-template-columns: minmax(0, 1fr);
    gap: 16px;
  }
  .programme-row :deep(.times) {
    justify-content: flex-start;
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .programme-row :deep(.slot) {
    width: auto;
    min-width: 0;
  }
  .movie-link h2 {
    font-size: 19px;
  }
  .movie-link p {
    margin: 4px 0;
  }
  .toolbar .periods {
    gap: 6px;
  }
  .toolbar .p-select {
    width: 100%;
  }
  .periods button {
    padding: 8px 10px;
    font-size: 13px;
  }
}
@media (max-width: 550px) {
  .programme-title .search {
    flex-basis: 100%;
    max-width: none;
  }
  .toolbar .periods {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    width: 100%;
  }
  .periods button {
    padding: 8px 0;
    font-size: clamp(11px, 3.2vw, 13px);
  }
}
@media (max-width: 359px) {
  .programme-row :deep(.times) {
    grid-template-columns: 1fr;
  }
}
</style>
