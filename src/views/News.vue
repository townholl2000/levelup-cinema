<script setup>
import { computed, ref, onUnmounted } from "vue";
import { useRoute } from "vue-router";
import { db, byId, day } from "../store";
import { art, dateLabel } from "../data";
const route = useRoute(),
  sort = ref("Newest first"),
  clock = ref(Date.now());
const timer = setInterval(() => (clock.value = Date.now()), 1000);
onUnmounted(() => clearInterval(timer));
const news = computed(() =>
  [...db.news]
    .sort(
      (a, b) =>
        (sort.value === "Newest first" ? 1 : -1) *
        b.createdAt.localeCompare(a.createdAt),
    )
    .sort(
      (a, b) =>
        Number(b.id == route.query.story) - Number(a.id == route.query.story),
    ),
);
const film = (n) => byId("movies", n.movieId);
const wide = (n) => art(film(n)?.art + "-bg");
const imageFor = (n) => wide(n) || art(film(n)?.art);
function countdown(m) {
  const secs = Math.max(
    0,
    Math.floor((new Date(m.release + "T00:00:00+05:00") - clock.value) / 1000),
  );
  return (
    Math.floor(secs / 86400) +
    "d " +
    Math.floor((secs / 3600) % 24) +
    "h " +
    Math.floor((secs / 60) % 60) +
    "m " +
    (secs % 60) +
    "s"
  );
}
</script>
<template>
  <section class="wrap page news">
    <div class="split heading">
      <h1>Cinema News</h1>
      <Select
        v-model="sort"
        :options="['Newest first', 'Oldest first']"
        aria-label="Sort news"
        @change="$router.replace('/news')"
      />
    </div>
    <div v-if="!news.length" class="empty">
      <i class="pi pi-book" />
      <h2>No stories yet</h2>
      <RouterLink class="link" to="/movies">Explore movies</RouterLink>
    </div>
    <article
      v-for="(n, i) in news"
      :key="n.id"
      class="story"
      :class="{ lead: i === 0 }"
    >
      <div class="visual" v-if="imageFor(n)">
        <img :src="imageFor(n)" :class="{ cover: !wide(n) }" alt="" />
        <img class="jacket" v-if="!wide(n)" :src="imageFor(n)" alt="" />
      </div>
      <div class="text">
        <time :datetime="n.createdAt"
          >{{ dateLabel(n.createdAt) }} {{ n.createdAt.slice(0, 4) }}</time
        >
        <h2>{{ n.title }}</h2>
        <p>{{ n.text }}</p>
        <div class="countdown" v-if="film(n)?.release > day">
          <i class="pi pi-clock" />Opens in {{ countdown(film(n)) }}
        </div>
        <RouterLink
          v-if="film(n)"
          :to="'/movie/' + n.movieId"
          :class="i === 0 ? 'btn' : 'link'"
          >View movie<i class="pi pi-arrow-right"
        /></RouterLink>
      </div>
    </article>
  </section>
</template>
<style scoped>
.news {
  max-width: 1280px;
}
.heading {
  margin-bottom: 36px;
}
.heading .p-select {
  min-width: 154px;
}
.story {
  display: flex;
  align-items: center;
  padding: 32px 0;
  gap: clamp(24px, 4.2vw, 72px);
  border-top: 1px solid var(--line);
  animation: rise var(--in);
}
.story.lead {
  padding: 0 0 40px;
  border: none;
}
.visual {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  width: 34%;
  aspect-ratio: 1.95;
  flex-shrink: 0;
  border-radius: var(--r);
  display: grid;
  place-items: center;
  background: var(--surface);
}
.lead .visual {
  width: 52%;
  border-radius: 20px;
  aspect-ratio: 1.85;
}
.visual img {
  position: absolute;
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center 32%;
}
.visual img.cover {
  filter: blur(16px) brightness(0.73);
  transform: scale(1.14);
}
.visual .jacket {
  height: 85%;
  aspect-ratio: 2/3;
  width: auto;
  box-shadow: var(--shade);
  border-radius: 10px;
}
.text {
  max-width: 700px;
  min-width: 0;
}
time {
  font-size: 13px;
  font-weight: 650;
  color: var(--muted);
}
.lead h2 {
  font-size: clamp(28px, 2.65vw, 44px);
  max-width: 17em;
}
h2 {
  margin: 10px 0 12px;
  font-size: clamp(21px, 1.9vw, 30px);
}
.text p {
  margin: 0 0 18px;
  color: var(--copy);
  font-size: 16px;
  white-space: pre-wrap;
}
.countdown {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: 14px;
  font-weight: 750;
  color: var(--accent);
  margin-bottom: 22px;
  font-variant-numeric: tabular-nums;
}
.btn i {
  font-size: 13px;
}
@media (max-width: 900px) {
  .lead .visual {
    width: 45%;
    aspect-ratio: 1.25;
  }
  .visual {
    aspect-ratio: 1.3;
  }
}
@media (max-width: 700px) {
  .story {
    flex-direction: column;
    align-items: stretch;
    gap: 18px;
    padding: 24px 0;
  }
  .story.lead {
    padding-bottom: 30px;
  }
  .story .visual {
    width: 100%;
    aspect-ratio: 1.8;
    border-radius: var(--r);
  }
  .heading {
    margin-bottom: 26px;
  }
  .heading h1 {
    font-size: clamp(24px, 7vw, 32px);
  }
  .heading .p-select {
    min-width: 0;
    font-size: 12px;
    min-height: 40px;
    padding-inline: 10px;
  }
  .text p {
    font-size: 15px;
  }
}
</style>
