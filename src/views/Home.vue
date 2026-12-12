<script setup>
import { computed, ref, watch } from "vue";
import { db, day, upcoming, byId } from "../store";
import { features, art, dateLabel } from "../data";
import { startBooking } from "../booking";
import Grid from "../components/Grid.vue";
import Meta from "../components/Meta.vue";
const index = ref(0),
  soon = ref(false);
const showing = computed(() => {
  const ids = new Set(upcoming.value.map((s) => s.movieId));
  return db.movies.filter((m) => m.release <= day.value && ids.has(m.id));
});
const coming = computed(() =>
  db.movies
    .filter((m) => m.release > day.value)
    .sort((a, b) => a.release.localeCompare(b.release)),
);
const slides = computed(() => {
  const picked = features
    .map((key) => showing.value.find((m) => m.art === key))
    .filter(Boolean);
  if (picked.length) return picked;
  return (
    showing.value.length
      ? showing.value
      : coming.value.length
        ? coming.value
        : db.movies
  ).slice(0, 4);
});
const hero = computed(() => slides.value[index.value] || slides.value[0]);
const canBook = computed(() =>
  upcoming.value.some((s) => s.movieId === hero.value?.id),
);
const list = computed(() => (soon.value ? coming.value : showing.value));
const picture = (m) => art(m.art + "-bg") || art(m.art);
watch(slides, (list) => {
  if (index.value >= list.length) index.value = 0;
});
function move(n) {
  if (slides.value.length > 1)
    index.value = (index.value + n + slides.value.length) % slides.value.length;
}
let start;
function touch(e) {
  start = e.touches.length === 1 ? e.touches[0] : null;
}
function swipe(e) {
  if (!start) return;
  const dx = e.changedTouches[0].clientX - start.clientX,
    dy = e.changedTouches[0].clientY - start.clientY;
  if (Math.abs(dx) > 52 && Math.abs(dx) > Math.abs(dy) * 1.5)
    move(dx > 0 ? -1 : 1);
  start = null;
}
</script>
<template>
  <div class="home">
    <section
      class="hero"
      v-if="hero"
      aria-label="Featured movies"
      aria-roledescription="carousel"
      @keydown.left.prevent="move(-1)"
      @keydown.right.prevent="move(1)"
      @touchstart.passive="touch"
      @touchend.passive="swipe"
    >
      <div class="scene">
        <Transition name="cross">
          <img
            v-if="picture(hero)"
            :class="[
              'backdrop',
              features.includes(hero.art) ? hero.art : 'alternate',
            ]"
            :key="hero.id"
            :src="picture(hero)"
            alt=""
            fetchpriority="high"
          />
        </Transition>
      </div>
      <div class="wrap hero-content">
        <div class="copy" :key="hero.id" aria-live="polite">
          <div class="eyebrow">Featured Movie</div>
          <h1
            :class="{
              long: hero.title.length > 15,
              extended: hero.title.length > 25,
            }"
          >
            {{ hero.title }}
          </h1>
          <Meta :movie="hero" />
          <p>{{ hero.description }}</p>
          <div class="row actions">
            <button v-if="canBook" class="btn" @click="startBooking(hero.id)">
              <i class="pi pi-ticket" aria-hidden="true" />Book Tickets
            </button>
            <RouterLink class="btn glass" :to="'/movie/' + hero.id"
              ><i class="pi pi-info-circle" aria-hidden="true" />More
              Info</RouterLink
            >
          </div>
        </div>
        <div v-if="slides.length > 1" class="controls">
          <div class="position">
            <b>0{{ index + 1 }}</b>
            <div class="ticks" role="group" aria-label="Choose featured movie">
              <button
                v-for="(m, i) in slides"
                :key="m.id"
                :aria-label="'Show ' + m.title"
                :aria-pressed="hero.id === m.id"
                @click="index = i"
              ></button>
            </div>
            <span>0{{ slides.length }}</span>
          </div>
          <div class="reel">
            <button class="circle" aria-label="Previous film" @click="move(-1)">
              <i class="pi pi-chevron-left" />
            </button>
            <div class="frames">
              <button
                v-for="(m, i) in slides"
                :key="m.id"
                :class="{ current: i === index }"
                :aria-label="m.title + ' preview'"
                :aria-pressed="i === index"
                :title="m.title"
                @click="index = i"
              >
                <img v-if="picture(m)" :src="picture(m)" alt="" /><i
                  v-else
                  class="pi pi-video"
                />
              </button>
            </div>
            <button class="circle" aria-label="Next film" @click="move(1)">
              <i class="pi pi-chevron-right" />
            </button>
          </div>
        </div>
      </div>
    </section>
    <div class="wrap home-content">
      <section>
        <div class="split section-head">
          <div class="tabs" role="group" aria-label="Movie availability">
            <button :aria-pressed="!soon" @click="soon = false">
              Now Showing
            </button>
            <button :aria-pressed="soon" @click="soon = true">
              Coming Soon
            </button>
          </div>
          <RouterLink
            class="link"
            :to="soon ? '/movies?when=soon' : '/movies?when=now'"
            >View all<i class="pi pi-arrow-right"
          /></RouterLink>
        </div>
        <Grid
          class="featured-grid"
          :movies="list.slice(0, 6)"
          :key="String(soon)"
        />
        <div class="empty" v-if="!list.length">
          <i class="pi pi-calendar" />
          <h2>
            {{ soon ? "No new releases scheduled" : "No upcoming screenings" }}
          </h2>
          <RouterLink class="link" to="/movies"
            >Browse movies<i class="pi pi-arrow-right"
          /></RouterLink>
        </div>
      </section>
      <section v-if="db.news.length">
        <div class="split section-head">
          <h2>Cinema News</h2>
          <RouterLink to="/news" class="link"
            >All news<i class="pi pi-arrow-right"
          /></RouterLink>
        </div>
        <div class="stories">
          <RouterLink
            v-for="n in db.news.slice(0, 3)"
            :key="n.id"
            :to="'/news?story=' + n.id"
          >
            <div class="story-image">
              <img
                v-if="
                  n.movieId &&
                  byId('movies', n.movieId) &&
                  picture(byId('movies', n.movieId))
                "
                :src="picture(byId('movies', n.movieId))"
                alt=""
                loading="lazy"
              /><i v-else class="pi pi-video" />
            </div>
            <small>{{ dateLabel(n.createdAt) }}</small>
            <h3>{{ n.title }}<i class="pi pi-arrow-up-right" /></h3>
          </RouterLink>
        </div>
      </section>
    </div>
  </div>
</template>
