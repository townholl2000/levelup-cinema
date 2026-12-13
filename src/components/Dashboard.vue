<script setup>
import { computed, ref, watch } from "vue";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Chart from "primevue/chart";
import { db, theme, byId } from "../store";
import { api } from "../auth";
import { money, art } from "../data";
const range = ref(7),
  film = ref(null),
  loading = ref(false),
  error = ref("");
const stats = ref({
  sold: 0,
  count: 0,
  sum: 0,
  statuses: [],
  daily: [],
  groups: [],
});
let revision = 0;
async function load() {
  const id = ++revision;
  loading.value = true;
  error.value = "";
  try {
    const result = await api(
      "admin/dashboard?days=" +
        range.value +
        (film.value ? "&movieId=" + film.value : ""),
    );
    if (id === revision) stats.value = result;
  } catch (e) {
    if (id === revision) error.value = e.message;
  } finally {
    if (id === revision) loading.value = false;
  }
}
watch([range, film], load, { immediate: true });
const metrics = computed(() => [
  { name: "Revenue", value: money(stats.value.sum), icon: "wallet" },
  { name: "Tickets sold", value: stats.value.sold, icon: "ticket" },
  { name: "Bookings", value: stats.value.count, icon: "receipt" },
  { name: "Pending", value: stats.value.statuses[1] || 0, icon: "clock" },
]);
const labels = ["Confirmed", "Pending", "Cancelled"];
const colors = ["#8B5CF6", "#F4B860", "#F87171"];
const fields = {
  name: "Movie",
  count: "Bookings",
  sold: "Tickets sold",
  sum: "Revenue",
  average: "Avg. order",
  minimum: "Min.",
  maximum: "Max.",
};
const bars = computed(() => ({
  labels: stats.value.daily.map((d) => d.label.split("-").reverse().join("/")),
  datasets: [
    {
      label: "Revenue",
      data: stats.value.daily.map((d) => d.amount),
      backgroundColor: (ctx) => {
        const { ctx: canvas, chartArea } = ctx.chart;
        if (!chartArea) return "#8B5CF6";
        const gradient = canvas.createLinearGradient(
          0,
          chartArea.top,
          0,
          chartArea.bottom,
        );
        gradient.addColorStop(0, "#AB8AFF");
        gradient.addColorStop(1, "#7744E6");
        return gradient;
      },
      hoverBackgroundColor: "#BAA6FF",
      borderRadius: 7,
      maxBarThickness: 48,
    },
  ],
}));
const pie = computed(() => ({
  labels,
  datasets: [
    {
      data: stats.value.statuses,
      backgroundColor: colors,
      borderWidth: 0,
      spacing: 3,
      borderRadius: 5,
    },
  ],
}));
const color = computed(() => (theme.value === "dark" ? "#aaaab7" : "#626076"));
const font = { family: '"Manrope Variable",sans-serif', size: 12, weight: 600 };
const base = {
  responsive: true,
  maintainAspectRatio: false,
  animation: matchMedia("(prefers-reduced-motion: reduce)").matches
    ? false
    : { duration: 300 },
};
const barOpts = computed(() => ({
  ...base,
  plugins: {
    legend: { display: false },
    tooltip: {
      displayColors: false,
      callbacks: { label: (c) => money(c.raw) },
    },
  },
  scales: {
    x: {
      grid: { display: false },
      border: { display: false },
      ticks: {
        font,
        color: color.value,
        maxTicksLimit: 7,
        autoSkipPadding: 12,
        maxRotation: 0,
        padding: 8,
      },
    },
    y: {
      beginAtZero: true,
      border: { display: false, dash: [4, 4] },
      ticks: {
        font,
        padding: 10,
        color: color.value,
        maxTicksLimit: 6,
        callback: (v) =>
          new Intl.NumberFormat("en", {
            notation: "compact",
            maximumFractionDigits: 1,
          }).format(v),
      },
      grid: { color: "#8a88a32b", drawTicks: false },
    },
  },
}));
const pieOpts = {
  ...base,
  cutout: "78%",
  plugins: { legend: { display: false } },
};
const thumb = (id) => art(byId("movies", id)?.art);
</script>
<template>
  <div class="dashboard" :aria-busy="loading">
    <div class="split workspace-title">
      <h1>Dashboard</h1>
      <div class="row scopes">
        <Select
          v-model="range"
          :options="[
            { text: 'Today', n: 1 },
            { text: 'Last 7 days', n: 7 },
            { text: 'Last 30 days', n: 30 },
          ]"
          option-label="text"
          option-value="n"
          aria-label="Booking period"
        />
        <Select
          v-model="film"
          :options="db.movies"
          option-label="title"
          option-value="id"
          showClear
          placeholder="All movies"
          aria-label="Movie filter"
        />
        <Button
          label="Refresh"
          outlined
          icon="pi pi-refresh"
          aria-label="Refresh"
          @click="load"
          :loading="loading"
        />
      </div>
    </div>
    <p class="error" role="alert" v-if="error">{{ error }}</p>
    <div
      v-else-if="loading && !stats.daily.length"
      class="skeleton dashboard-load"
      role="status"
      aria-label="Loading dashboard"
    ></div>
    <template v-else>
      <p class="metric-help">
        Revenue includes confirmed bookings by booking date, including imported
        orders. Refunds remove their original value.
      </p>
      <div class="metrics">
        <article class="box" v-for="m in metrics" :key="m.name">
          <div class="split">
            <span>{{ m.name }}</span><i :class="'pi pi-' + m.icon" />
          </div>
          <h2>{{ m.value }}</h2>
        </article>
      </div>
      <div class="charts">
        <section class="box">
          <div class="split">
            <h3>Daily revenue</h3>
            <small>KZT</small>
          </div>
          <Chart
            type="bar"
            :data="bars"
            :options="barOpts"
            class="graph"
            :canvas-props="{
              'aria-label': 'Daily revenue in tenge',
              role: 'img',
            }"
          />
          <span class="sr-only" v-for="d in stats.daily" :key="d.i"
            >{{ d.label }} {{ money(d.amount) }}</span
          >
        </section>
        <section class="box">
          <h3>Booking status</h3>
          <div v-if="stats.count" class="distribution">
            <div class="donut">
              <Chart
                type="doughnut"
                :data="pie"
                :options="pieOpts"
                class="graph"
                :canvas-props="{
                  'aria-label': 'Bookings by status',
                  role: 'img',
                }"
              />
              <div>
                <b>{{ stats.count }}</b><small>Bookings</small>
              </div>
            </div>
            <dl class="key">
              <div v-for="(label, i) in labels" :key="label">
                <dt><span :style="{ background: colors[i] }" />{{ label }}</dt>
                <dd>{{ stats.statuses[i] }}</dd>
              </div>
            </dl>
          </div>
          <p class="empty" v-else>No bookings in this period.</p>
        </section>
      </div>
      <div class="performance">
        <h3>Movie performance</h3>
        <p>
          Grouped by booking date in Almaty. Only confirmed bookings count
          towards sales and revenue.
        </p>
        <DataTable
          :value="stats.groups"
          :key="range + '-' + film"
          data-key="film"
          class="records performance-list"
          removable-sort
          paginator
          :alwaysShowPaginator="false"
          :rows="10"
          paginator-template="PrevPageLink PageLinks NextPageLink"
          :page-link-size="3"
        >
          <template #empty><p class="empty">No bookings found.</p></template>
          <Column
            v-for="(label, key) in fields"
            :key="key"
            :header="label"
            :field="key"
            sortable
          >
            <template #body="{ data }">
              <div class="cell" :data-label="label">
                <img
                  v-if="key === 'name' && thumb(data.film)"
                  :src="thumb(data.film)"
                  alt=""
                />
                <span>{{
                  ["name", "count", "sold"].includes(key)
                    ? data[key]
                    : data[key] == null
                      ? "—"
                      : money(data[key])
                }}</span>
              </div>
            </template>
          </Column>
        </DataTable>
      </div>
    </template>
  </div>
</template>

<style scoped>
.metric-help {
  font-size: 13px;
  color: var(--muted);
  margin-bottom: 18px;
}
</style>
