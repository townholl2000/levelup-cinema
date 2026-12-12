<script setup>
import { dateLabel, duration } from "../data";
import { day, genre, upcoming } from "../store";
import { startBooking } from "../booking";
import Poster from "./Poster.vue";
import { computed } from "vue";
const props = defineProps({ movies: Array, showDate: String });
const scheduled = computed(
  () =>
    new Set(
      upcoming.value
        .filter((s) => !props.showDate || s.date === props.showDate)
        .map((s) => s.movieId),
    ),
);
function details(m) {
  return {
    path: "/movie/" + m.id,
    query: props.showDate ? { date: props.showDate } : {},
  };
}
</script>
<template>
  <div class="grid">
    <article
      class="film"
      v-for="(m, i) in movies"
      :key="m.id"
      :style="{ '--i': Math.min(i, 5) }"
    >
      <RouterLink class="card-link" :to="details(m)" :aria-label="m.title">
        <Poster :movie="m">
          <span class="score"
            ><i class="pi pi-star-fill" aria-hidden="true" />{{
              m.rating.toFixed(1)
            }}</span
          >
          <span class="age">{{ m.age }}</span>
          <span class="more"><i class="pi pi-info-circle" />More Info</span>
        </Poster>
        <h3>{{ m.title }}</h3>
      </RouterLink>
      <p>{{ genre(m) }} <span>·</span> {{ duration(m.duration) }}</p>
      <small v-if="m.release > day" class="accent release"
        >From {{ dateLabel(m.release) }}</small
      >
      <button
        v-if="scheduled.has(m.id)"
        class="quick-book"
        :aria-label="'Book tickets for ' + m.title"
        @click="startBooking(m.id, null, [], showDate)"
      >
        <i class="pi pi-ticket" />Book Tickets
      </button>
      <RouterLink v-else class="quick-book" :to="details(m)"
        >More Info<i class="pi pi-arrow-up-right"
      /></RouterLink>
    </article>
  </div>
</template>
