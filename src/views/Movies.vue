<script setup>
import { computed, ref, watch, nextTick } from "vue";
import { useRoute, useRouter } from "vue-router";
import { db, day, upcoming, genre } from "../store";
import { dateLabel } from "../data";
import Grid from "../components/Grid.vue";
const route = useRoute(),
  router = useRouter(),
  availability = { now: "Now Showing", soon: "Coming Soon" },
  when = computed({
    get: () =>
      Object.hasOwn(availability, route.query.when)
        ? availability[route.query.when]
        : "All Movies",
    set: (value) =>
      router.replace({
        query: {
          ...route.query,
          when: Object.keys(availability).find(
            (key) => availability[key] === value,
          ),
        },
      }),
  }),
  input = ref(),
  q = ref(""),
  category = ref(null),
  sort = ref("Featured"),
  date = ref(null);
watch(
  () => route.query.search,
  async (value) => {
    if (value) {
      await nextTick();
      input.value?.$el?.focus();
    }
  },
  { immediate: true },
);
const dates = computed(() =>
  [...new Set(upcoming.value.map((s) => s.date))].map((d) => ({
    label: dateLabel(d),
    value: d,
  })),
);
const movies = computed(() => {
  const term = q.value.toLowerCase().trim();
  const result = db.movies.filter(
    (m) =>
      (!category.value || m.genreId === category.value) &&
      [m.title, m.director, genre(m)].some((t) =>
        t.toLowerCase().includes(term),
      ) &&
      (when.value === "All Movies" ||
        (when.value === "Coming Soon"
          ? m.release > day.value
          : m.release <= day.value &&
            upcoming.value.some((s) => s.movieId === m.id))) &&
      (!date.value ||
        upcoming.value.some(
          (s) => s.movieId === m.id && s.date === date.value,
        )),
  );
  if (sort.value === "Top rated") result.sort((a, b) => b.rating - a.rating);
  if (sort.value === "Title A–Z")
    result.sort((a, b) => a.title.localeCompare(b.title));
  if (sort.value === "Newest") result.sort((a, b) => b.year - a.year);
  return result;
});
function clear() {
  category.value = date.value = null;
  q.value = "";
  when.value = "All Movies";
  sort.value = "Featured";
}
</script>
<template>
  <section class="wrap page catalogue">
    <div class="split catalogue-head">
      <h1>Movies</h1>
      <div class="search">
        <i class="pi pi-search" aria-hidden="true" />
        <InputText
          id="catalog-search"
          ref="input"
          v-model="q"
          maxlength="128"
          aria-label="Search titles or directors"
          placeholder="Search movies, genres or directors"
          @keydown.esc="q = ''"
        />
        <button
          class="icon"
          v-if="q"
          aria-label="Clear search"
          @click="
            q = '';
            input.$el.focus();
          "
        >
          <i class="pi pi-times" />
        </button>
      </div>
    </div>
    <div class="split choices">
      <div class="segment" role="group" aria-label="Availability">
        <button
          v-for="label in ['All Movies', 'Now Showing', 'Coming Soon']"
          :key="label"
          :aria-pressed="label === when"
          @click="when = label"
        >
          {{ label }}
        </button>
      </div>
      <div class="filters">
        <Select
          v-model="date"
          :options="dates"
          option-label="label"
          option-value="value"
          showClear
          placeholder="Any date"
          aria-label="Show date"
        >
          <template #value="{ value }"
            ><i class="pi pi-calendar" />{{
              value ? dateLabel(value) : "Any date"
            }}</template
          >
        </Select>
        <Select
          v-model="sort"
          :options="['Featured', 'Top rated', 'Newest', 'Title A–Z']"
          aria-label="Sort movies"
        >
          <template #value="{ value }"
            ><i class="pi pi-sort-alt" />{{ value }}</template
          >
        </Select>
      </div>
    </div>
    <div class="chips" role="group" aria-label="Genres">
      <button
        :class="{ active: !category }"
        :aria-pressed="!category"
        @click="category = null"
      >
        All genres
      </button>
      <button
        v-for="g in db.genres"
        :key="g.id"
        :class="{ active: category === g.id }"
        :aria-pressed="category === g.id"
        @click="category = g.id"
      >
        {{ g.name }}
      </button>
    </div>
    <div class="split results">
      <span aria-live="polite"
        >{{ movies.length }}
        {{ movies.length === 1 ? "movie" : "movies" }}</span
      >
      <button
        class="link"
        v-if="
          movies.length &&
          (q ||
            category ||
            date ||
            when !== 'All Movies' ||
            sort !== 'Featured')
        "
        @click="clear"
      >
        <i class="pi pi-refresh" />Reset filters
      </button>
    </div>
    <Grid :movies="movies" :show-date="date" />
    <div class="empty" v-if="!movies.length">
      <i class="pi pi-search" />
      <h2>No matching movies</h2>
      <p>Try another title, genre or date.</p>
      <button class="btn" @click="clear">Reset filters</button>
    </div>
  </section>
</template>
<style scoped>
.catalogue-head {
  margin-bottom: 36px;
  gap: 32px;
}
.catalogue-head .search {
  max-width: 560px;
}
.catalogue-head .search input {
  height: 56px;
  font-size: 16px;
  border-radius: 16px;
  padding-inline: 52px 46px;
}
.search > .pi {
  left: 20px;
  font-size: 18px;
}
.choices {
  border-block: 1px solid var(--line);
  padding: 20px 0;
  margin-bottom: 24px;
}
.segment {
  padding: 4px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 16px;
  display: flex;
  gap: 3px;
}
.segment button {
  font-size: 14px;
  font-weight: 700;
  color: var(--muted);
  border-radius: 12px;
  padding: 10px 19px;
}
.segment button:hover {
  color: var(--fg);
}
.segment [aria-pressed="true"] {
  background: var(--tint);
  color: var(--accent);
}
.filters .p-select {
  min-width: 170px;
}
.filters .pi {
  font-size: 14px;
  color: var(--muted);
  margin-right: 10px;
}
.results {
  color: var(--muted);
  font-size: 14px;
  margin: 28px 0 18px;
  min-height: 24px;
}
@media (max-width: 900px) {
  .catalogue-head {
    gap: 20px;
    margin-bottom: 24px;
  }
  .catalogue-head .search {
    max-width: 440px;
  }
  .choices {
    gap: 14px;
    padding-block: 16px;
  }
  .segment button {
    font-size: 13px;
    padding-inline: 12px;
  }
  .filters .p-select {
    min-width: 150px;
  }
}
@media (max-width: 760px) {
  .catalogue-head .search {
    flex: 1 0 100%;
    max-width: 100%;
  }
  .catalogue-head .search input {
    height: 50px;
    padding-left: 42px;
    font-size: 15px;
  }
  .search > .pi {
    left: 15px;
    font-size: 16px;
  }
  .choices {
    border: 0;
    margin-bottom: 16px;
    padding: 0;
  }
  .segment,
  .filters {
    width: 100%;
  }
  .segment button,
  .filters .p-select {
    flex: 1;
    white-space: nowrap;
    min-width: 0;
    font-size: 13px;
  }
  .segment button {
    padding-inline: 4px;
    flex: auto;
  }
  .filters .p-select {
    padding-inline: 10px 8px;
    gap: 3px;
  }
  .filters .pi {
    font-size: 12px;
    margin-right: 6px;
  }
  .results {
    margin: 18px 0 12px;
  }
  .chips {
    flex-wrap: nowrap;
    overflow-x: auto;
    margin-inline: calc(0px - var(--side));
    padding: 4px var(--side);
    scrollbar-width: none;
    mask-image: linear-gradient(90deg, black 95%, transparent);
  }
  .chips button {
    flex-shrink: 0;
  }
}
</style>
