<script setup>
import { computed, ref, onMounted, watch } from "vue";
import { useRoute } from "vue-router";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Textarea from "primevue/textarea";
import { api, mutate } from "../auth";
import TicketCheck from "../components/TicketCheck.vue";
import Dashboard from "../components/Dashboard.vue";
import {
  db,
  byId,
  upsert,
  remove,
  status,
  admin,
  day,
  now,
  refresh,
} from "../store";
import { money, art, start, date, dateLabel } from "../data";
import { useFeedback } from "../feedback";
const route = useRoute(),
  { ask, run } = useFeedback();
const sections = {
  dashboard: "chart-bar",
  movies: "video",
  genres: "tags",
  halls: "th-large",
  sessions: "calendar",
  bookings: "ticket",
  payments: "wallet",
  users: "users",
  reviews: "star",
  news: "megaphone",
  checkin: "qrcode",
};
const tab = route.params.section || "dashboard";
const label = tab === "news" ? "story" : tab.slice(0, -1);
const capitalized = (s) =>
  s === "checkin" ? "Ticket check" : s[0].toUpperCase() + s.slice(1);
const groups = [
  { name: "Overview", keys: ["dashboard"] },
  {
    name: "Programme",
    keys: ["movies", "genres", "halls", "sessions", "news"],
  },
  {
    name: "Operations",
    keys: ["bookings", "checkin", "payments", "users", "reviews"],
  },
];
const requests = computed(
  () =>
    db.bookings.filter(
      (b) =>
        b.refundStatus === "requested" &&
        start(byId("sessions", b.sessionId)) > now.value,
    ).length,
);
const pending = computed(
  () => db.bookings.filter((b) => b.status === "pending").length,
);
const saving = ref(false),
  refreshing = ref(false),
  first = ref(0),
  limit = ref(10);
const filtered = ref(null);
async function reload() {
  if (refreshing.value) return;
  refreshing.value = true;
  try {
    if (tab === "users") await loadUsers();
    else await run(refresh, "Records updated");
  } finally {
    refreshing.value = false;
  }
}
const q = ref(""),
  filter = ref(
    tab === "sessions"
      ? "Upcoming"
      : tab === "bookings" && route.query.status === "pending"
        ? "Pending"
        : "All",
  ),
  visible = ref(false),
  draft = ref({}),
  error = ref("");
const users = ref([]),
  usersError = ref(""),
  loadingUsers = ref(false);
async function loadUsers() {
  loadingUsers.value = true;
  usersError.value = "";
  try {
    users.value = await api("admin/users");
  } catch (e) {
    usersError.value = e.message;
    users.value = [];
  } finally {
    loadingUsers.value = false;
  }
}
async function changeAccess(user) {
  loadingUsers.value = true;
  try {
    const data = await api("admin/users/" + encodeURIComponent(user.id), {
      method: "PATCH",
      body: JSON.stringify({ active: !user.active }),
    });
    Object.assign(user, data);
  } finally {
    loadingUsers.value = false;
  }
}
onMounted(() => {
  if (tab === "users") loadUsers();
});
const requestsFilter = "Requests";
const options = {
  payments: ["All", "Payment", "Refund"],
  bookings: [
    "All",
    "Pending",
    "Confirmed",
    "Cancelled",
    requestsFilter,
    "Checked in",
  ],
  sessions: ["All", "Upcoming", "Paused", "Cancelled", "Past"],
  users: ["All", "Active", "Disabled"],
  movies: ["All", "Released", "Coming soon"],
};
const columns = {
  movies: ["Title", "Genre", "Year", "Runtime", "Age", "Rating"],
  genres: ["Name", "Movies"],
  halls: ["Name", "Rows", "Columns", "Capacity"],
  sessions: ["Movie", "Hall", "Date", "Time", "Price", "Sales"],
  news: ["Headline", "Movie", "Published"],
  payments: [
    "Transaction",
    "Booking",
    "Viewer",
    "Method",
    "Amount",
    "Date",
    "Type",
  ],
  bookings: [
    "Booking",
    "Viewer",
    "Movie",
    "Screening",
    "Seats",
    "Total",
    "Status",
  ],
  users: ["Name", "Email", "Role", "Status"],
  reviews: ["Movie", "Author", "Score", "Review", "Date"],
};
const title = (id) => byId("movies", id)?.title,
  name = (id) => byId("users", id)?.name,
  hall = (id) => byId("halls", id)?.name;
function display(r) {
  switch (tab) {
    case "news":
      return [r.title, title(r.movieId) || "Cinema news", r.createdAt];
    case "movies":
      return [
        r.title,
        byId("genres", r.genreId)?.name,
        r.year,
        r.duration + " min",
        r.age,
        r.rating.toFixed(1),
      ];
    case "genres":
      return [r.name, db.movies.filter((m) => m.genreId === r.id).length];
    case "halls":
      return [r.name, r.rows, r.columns, r.rows * r.columns];
    case "sessions":
      return [
        title(r.movieId),
        hall(r.hallId),
        r.date,
        r.time,
        money(r.price),
        r.sales === "cancelled"
          ? "Cancelled"
          : start(r) <= now.value
            ? "Past"
            : r.sales === "paused"
              ? "Paused"
              : "Open",
      ];
    case "payments":
      return [
        "TX-" + r.id,
        "#CN-" + r.bookingId,
        name(r.userId),
        r.method,
        money(r.amount),
        r.createdAt,
        r.kind,
      ];
    case "bookings": {
      const s = byId("sessions", r.sessionId);
      return [
        "#CN-" + r.id,
        name(r.userId),
        r.movieTitle,
        s.date + " " + s.time + " · " + r.hallName,
        r.seats.join(", "),
        money(r.total),
        r.status,
      ];
    }
    case "users":
      return [r.name, r.email, r.role, r.active ? "active" : "disabled"];
    case "reviews":
      return [
        title(r.movieId),
        name(r.userId),
        r.rating + "/10",
        r.text,
        r.createdAt,
      ];
  }
}
function matches(r) {
  if (filtered.value && tab === "movies" && r.genreId !== filtered.value)
    return false;
  if (
    filtered.value &&
    ["sessions", "reviews", "news"].includes(tab) &&
    r.movieId !== filtered.value
  )
    return false;
  if (
    filtered.value &&
    tab === "bookings" &&
    byId("sessions", r.sessionId)?.movieId !== filtered.value
  )
    return false;
  if (filter.value === "All") return true;
  if (tab === "sessions") {
    if (filter.value === "Cancelled") return r.sales === "cancelled";
    if (filter.value === "Paused")
      return r.sales === "paused" && start(r) > now.value;
    return (
      r.sales !== "cancelled" &&
      start(r) > now.value === (filter.value === "Upcoming")
    );
  }
  if (tab === "bookings" && filter.value === requestsFilter)
    return (
      r.refundStatus === "requested" &&
      start(byId("sessions", r.sessionId)) > now.value
    );
  if (tab === "bookings" && filter.value === "Checked in")
    return !!r.checkedInAt;
  if (tab === "users") return r.active === (filter.value === "Active");
  if (tab === "movies")
    return r.release > day.value === (filter.value === "Coming soon");
  if (tab === "payments") return r.kind === filter.value.toLowerCase();
  return r.status === filter.value.toLowerCase();
}
const rows = computed(() => {
  if (tab === "dashboard" || tab === "checkin") return [];
  const data = (tab === "users" ? users.value : db[tab])
    .filter(matches)
    .map((r) => ({ id: r.id, r, cells: display(r) }))
    .filter((o) =>
      [...o.cells, o.r.ticketCode, o.r.text, o.r.refundReason]
        .join(" ")
        .toLowerCase()
        .includes(q.value.toLowerCase().trim()),
    );
  if (tab === "sessions")
    return data.sort(
      (a, b) => (start(a.r) - start(b.r)) * (filter.value === "Past" ? -1 : 1),
    );
  return tab === "news" ? data : data.reverse();
});
watch([q, filter, filtered], () => (first.value = 0));
watch(
  () => rows.value.length,
  (n) => {
    if (first.value >= n)
      first.value = Math.max(
        0,
        Math.floor((n - 1) / limit.value) * limit.value,
      );
  },
);
const sortKeys = {
  Price: "price",
  Total: "total",
  Transaction: "id",
  Amount: "amount",
  Booking: tab === "payments" ? "bookingId" : "id",
  Runtime: "duration",
  Score: "rating",
  Rating: "rating",
};
function sortField(col, i) {
  if (col === "Age") return (entry) => parseInt(entry.r.age, 10);
  return sortKeys[col] ? "r." + sortKeys[col] : "cells." + i;
}
const fields = computed(
  () =>
    ({
      genres: [["name", "Name"]],
      news: [
        ["title", "Headline"],
        ["movieId", "Movie (optional)", db.movies],
        ["text", "Story", "textarea"],
      ],
      halls: [
        ["name", "Hall name"],
        ["rows", "Rows", "number", 1, 20],
        ["columns", "Seats per row", "number", 1, 20],
      ],
      movies: [
        ["title", "Title"],
        ["director", "Director"],
        ["genreId", "Genre", db.genres],
        ["year", "Year", "number", 1888, 2100],
        ["duration", "Runtime (min)", "number", 1, 600],
        ["rating", "Rating", "number", 0, 10, 0.1],
        ["age", "Age", ["0+", "6+", "12+", "16+", "18+", "21+"]],
        ["release", "First screening date", "date"],
        ["description", "Synopsis", "textarea"],
      ],
      sessions: [
        ["movieId", "Movie", db.movies],
        ["hallId", "Hall", db.halls],
        ["date", "Date", "date"],
        ["time", "Time", "time"],
        ["price", "Price (₸)", "number", 1, 1000000],
      ],
    })[tab],
);
function edit(row) {
  draft.value = row
    ? { ...row }
    : {
        movies: {
          year: new Date().getFullYear(),
          age: "12+",
          release: day.value,
          rating: 0,
          duration: 120,
          art: "",
        },
        halls: { rows: 6, columns: 10 },
        genres: {},
        news: { movieId: null },
        sessions: { date: date(1), time: "12:00", price: 2500 },
      }[tab];
  error.value = "";
  visible.value = true;
}
const reading = ref(false);
async function choosePoster(event) {
  const file = event.target.files[0];
  if (!file) return;
  const row = draft.value;
  error.value = "";
  try {
    reading.value = true;
    if (
      !["image/jpeg", "image/webp", "image/png"].includes(file.type) ||
      file.size > 250 * 1024
    )
      throw Error("Choose a JPEG, PNG or WebP file up to 250 KB.");
    const fileReader = new FileReader();
    const data = await new Promise((resolve, reject) => {
      fileReader.onload = () => resolve(fileReader.result);
      fileReader.onerror = () => reject(Error("Could not open this file."));
      fileReader.readAsDataURL(file);
    });
    const image = new Image();
    image.src = data;
    await image.decode();
    row.art = data;
  } catch (e) {
    event.target.value = "";
    error.value = e.message;
  } finally {
    reading.value = false;
  }
}
async function submit() {
  if (saving.value || reading.value) return;
  saving.value = true;
  try {
    for (const [key, , type] of fields.value) {
      const value = draft.value[key];
      if (tab === "news" && key === "movieId" && value == null) continue;
      if (
        value == null ||
        String(value).trim() === "" ||
        (type === "number" && !Number.isFinite(value))
      )
        throw Error("Complete all fields.");
    }
    await upsert(tab, draft.value);
    visible.value = false;
    filter.value = "All";
    q.value = "";
    filtered.value = null;
    first.value = 0;
    run(() => {}, "Record saved");
  } catch (e) {
    error.value = e.message;
  } finally {
    saving.value = false;
  }
}
const historyIds = computed(() => new Set(db.bookings.map((b) => b.sessionId)));
const activeIds = computed(
  () =>
    new Set(
      db.bookings
        .filter((b) => b.status !== "cancelled")
        .map((b) => b.sessionId),
    ),
);
const managed = ref(null);
const show = computed(() => byId("sessions", managed.value));
const showOrders = computed(() =>
  db.bookings.filter(
    (b) => b.sessionId === managed.value && b.status !== "cancelled",
  ),
);
const paidCount = computed(
  () =>
    showOrders.value.filter((b) => b.status === "confirmed" && b.method).length,
);
const changing = ref(false);
async function setSales(sales) {
  const sid = managed.value;
  if (changing.value || !sid) return;
  changing.value = true;
  try {
    await mutate("admin/sessions/" + sid + "/sales", "PATCH", { sales });
    managed.value = null;
  } finally {
    changing.value = false;
  }
}
function cancelShow() {
  const s = show.value;
  ask(
    "Cancel " +
      title(s.movieId) +
      " on " +
      s.date +
      " at " +
      s.time +
      "? This will close sales, revoke tickets and refund " +
      paidCount.value +
      " paid orders. This action is final.",
    () => setSales("cancelled"),
    "Cancel screening",
  );
}
function reviewRequest(b) {
  ask(
    "Decline the refund for #CN-" + b.id + "? This ticket will remain valid.",
    () => mutate("bookings/" + b.id + "/decline", "POST"),
    "Decline request",
  );
}
</script>
<template>
  <div v-if="admin" class="admin">
    <aside class="rail">
      <nav aria-label="Administration">
        <div v-for="g in groups" :key="g.name" class="rail-group">
          <small>{{ g.name }}</small>
          <RouterLink
            v-for="key in g.keys"
            :key="key"
            :class="{ active: tab === key }"
            :to="'/admin/' + key"
            :aria-current="tab === key ? 'page' : undefined"
          >
            <i :class="'pi pi-' + sections[key]" />{{ capitalized(key) }}
            <span
              v-if="key === 'bookings' && pending"
              :aria-label="pending + ' pending'"
              >{{ pending }}</span
            >
          </RouterLink>
        </div>
      </nav>
      <div class="rail-base">
        <i class="pi pi-map-marker" />
        <div>
          Almaty<small>{{ dateLabel(day) }} {{ day.slice(0, 4) }}</small>
        </div>
      </div>
    </aside>
    <section class="workspace">
      <Select
        class="admin-switch"
        :model-value="tab"
        :options="
          Object.keys(sections).map((key) => ({
            value: key,
            label: capitalized(key),
          }))
        "
        optionLabel="label"
        optionValue="value"
        aria-label="Admin section"
        @change="$router.push('/admin/' + $event.value)"
      >
        <template #value="{ value }"
          ><i :class="'pi pi-' + sections[value]" />{{
            capitalized(value)
          }}</template
        >
      </Select>
      <Dashboard v-if="tab === 'dashboard'" />
      <TicketCheck v-else-if="tab === 'checkin'" />
      <template v-else>
        <div class="split workspace-title">
          <h1>
            {{ capitalized(tab) }}
            <small>{{ rows.length.toLocaleString("en-US") }}</small>
          </h1>
          <div class="row shortcuts">
            <Button
              icon="pi pi-refresh"
              :loading="loadingUsers || refreshing"
              aria-label="Refresh"
              title="Refresh"
              outlined
              @click="reload"
            />
            <Button
              v-if="fields"
              icon="pi pi-plus"
              :label="'Add ' + label"
              @click="edit()"
            />
          </div>
        </div>
        <button
          v-if="tab === 'bookings' && requests"
          class="request-banner"
          @click="
            filter = requestsFilter;
            q = '';
            filtered = null;
          "
        >
          <i class="pi pi-replay" /> {{ requests }}
          {{ requests === 1 ? "refund request" : "refund requests" }} awaiting
          review <i class="pi pi-arrow-right" />
        </button>
        <p v-if="tab === 'payments'" class="ledger-note">
          Demo payments and refunds recorded at checkout. Imported bookings
          without a payment record are excluded.
        </p>
        <div class="filters admin-filters">
          <div class="search">
            <i class="pi pi-search" /><InputText
              v-model="q"
              :placeholder="
                tab === 'bookings'
                  ? 'Booking or ticket QR code'
                  : 'Search ' + tab
              "
              aria-label="Search records"
              @keydown.esc="q = ''"
            />
            <button
              v-if="q"
              class="icon"
              aria-label="Clear search"
              @click="q = ''"
            >
              <i class="pi pi-times" />
            </button>
          </div>
          <Select
            v-if="options[tab]"
            v-model="filter"
            :options="options[tab]"
            aria-label="Filter records"
          />
          <Select
            v-if="
              ['sessions', 'bookings', 'reviews', 'movies', 'news'].includes(
                tab,
              )
            "
            v-model="filtered"
            show-clear
            :options="tab === 'movies' ? db.genres : db.movies"
            :option-label="tab === 'movies' ? 'name' : 'title'"
            option-value="id"
            :placeholder="tab === 'movies' ? 'All genres' : 'All movies'"
            :aria-label="
              tab === 'movies' ? 'Filter by genre' : 'Filter by movie'
            "
          />
        </div>
        <p v-if="usersError" class="error" role="alert">{{ usersError }}</p>
        <DataTable
          :value="rows"
          :loading="loadingUsers || refreshing"
          dataKey="id"
          v-model:first="first"
          v-model:rows="limit"
          removable-sort
          paginator
          :always-show-paginator="false"
          :rows-per-page-options="[10, 20, 50]"
          :paginator-template="{
            '640px': 'PrevPageLink CurrentPageReport NextPageLink',
            default:
              'CurrentPageReport RowsPerPageDropdown PrevPageLink PageLinks NextPageLink',
          }"
          current-page-report-template="{first}–{last} of {totalRecords}"
          :page-link-size="3"
          :class="['records', 'list-' + tab]"
        >
          <template #empty
            ><div class="empty">
              <i class="pi pi-search" />
              <h3>No matching records</h3>
              <button
                class="link"
                v-if="q || filter !== 'All' || filtered"
                @click="
                  q = '';
                  filter = 'All';
                  filtered = null;
                "
              >
                Reset filters
              </button>
            </div></template
          >
          <Column
            v-for="(col, i) of columns[tab]"
            :key="col"
            :header="col"
            :sortable="!['Review', 'Seats'].includes(col)"
            :field="sortField(col, i)"
          >
            <template #body="{ data }">
              <div class="cell" :data-label="col">
                <img
                  v-if="tab === 'movies' && !i && art(data.r.art)"
                  :src="art(data.r.art)"
                  alt=""
                />
                <b v-if="tab === 'users' && !i" class="avatar">{{
                  data.r.name[0].toUpperCase()
                }}</b>
                <i
                  v-if="col === 'Rating' || col === 'Score'"
                  class="pi pi-star-fill"
                />
                <span
                  :class="
                    col === 'Type'
                      ? [
                          'pill',
                          data.r.kind === 'payment' ? 'confirmed' : 'cancelled',
                        ]
                      : col === 'Status'
                        ? ['pill', data.cells[i]]
                        : ''
                  "
                  >{{ data.cells[i] }}</span
                >
              </div>
            </template>
          </Column>
          <Column v-if="tab !== 'payments'" header="Actions"
            ><template #body="{ data }">
              <div class="row tools" v-if="tab === 'bookings'">
                <small
                  v-if="data.r.checkedInAt && data.r.status === 'confirmed'"
                  class="entry-done"
                  >Checked in</small
                >
                <template
                  v-else-if="
                    data.r.status === 'confirmed' &&
                    data.r.method &&
                    start(byId('sessions', data.r.sessionId)) > now
                  "
                >
                  <div
                    class="request-reason"
                    v-if="data.r.refundStatus === 'requested'"
                  >
                    <b>Refund requested</b>
                    <span>{{
                      data.r.refundReason || "No reason provided"
                    }}</span>
                    <button class="link" @click="reviewRequest(data.r)">
                      Decline
                    </button>
                  </div>
                  <small v-if="data.r.refundStatus === 'declined'"
                    >Declined</small
                  >
                  <button
                    class="danger refund"
                    @click="
                      ask(
                        'Refund ' +
                          money(data.r.total) +
                          ' for #CN-' +
                          data.id +
                          ' and release all seats? This is a simulated refund.',
                        () => mutate('bookings/' + data.id + '/refund', 'POST'),
                        'Refund',
                      )
                    "
                  >
                    {{
                      data.r.refundStatus === "requested"
                        ? "Approve refund"
                        : "Refund"
                    }}
                  </button></template
                >
                <small
                  v-else-if="data.r.status === 'cancelled' && data.r.method"
                  >Refunded</small
                >
                <template v-else-if="data.r.status === 'pending'">
                  <button
                    class="danger"
                    @click="
                      ask(
                        'Cancel booking #CN-' +
                          data.id +
                          ' and release its seats?',
                        () => status(data.id, 'cancelled'),
                        'Cancel booking',
                      )
                    "
                  >
                    Cancel
                  </button> </template
                ><small v-else>{{
                  data.r.expired
                    ? "Expired"
                    : data.r.status === "confirmed" && !data.r.method
                      ? "Imported"
                      : "Closed"
                }}</small>
              </div>
              <template v-else-if="tab === 'users'"
                ><button
                  v-if="data.r.role !== 'admin'"
                  class="link"
                  @click="
                    ask(
                      'Change access for ' + data.r.name + '?',
                      () => changeAccess(data.r),
                      data.r.active ? 'Disable' : 'Enable',
                    )
                  "
                >
                  {{ data.r.active ? "Disable" : "Enable" }}</button
                ><small v-else>Protected</small></template
              >
              <template v-else-if="tab === 'sessions'">
                <div
                  v-if="data.r.sales !== 'cancelled' && start(data.r) > now"
                  class="row tools session-tools"
                >
                  <button
                    class="link manage-screening"
                    @click="managed = data.id"
                  >
                    Manage
                  </button>
                  <button
                    v-if="!activeIds.has(data.id)"
                    class="icon"
                    aria-label="Edit session"
                    @click="edit(data.r)"
                  >
                    <i class="pi pi-pencil" />
                  </button>
                  <button
                    v-if="!historyIds.has(data.id)"
                    class="icon trash"
                    aria-label="Delete session"
                    @click="
                      ask('Remove this session?', () => remove(tab, data.id))
                    "
                  >
                    <i class="pi pi-trash" />
                  </button>
                </div>
                <small v-else>Archived</small>
              </template>
              <div class="row tools" v-else>
                <button
                  v-if="fields"
                  class="icon"
                  :aria-label="'Edit ' + label"
                  @click="edit(data.r)"
                >
                  <i aria-hidden="true" class="pi pi-pencil" />
                </button>
                <button
                  class="icon trash"
                  :aria-label="'Delete ' + label"
                  @click="
                    ask('Remove this ' + label + '?', () =>
                      remove(tab, data.id),
                    )
                  "
                >
                  <i aria-hidden="true" class="pi pi-trash" />
                </button>
              </div> </template
          ></Column>
        </DataTable>
      </template>
    </section>
    <Dialog
      :visible="!!show"
      header="Manage screening"
      class="account-dialog"
      modal
      :draggable="false"
      :closable="!changing"
      :close-on-escape="!changing"
      @update:visible="managed = null"
    >
      <div v-if="show" class="stack sales-panel">
        <div class="sales-overview">
          <h3>{{ title(show.movieId) }}</h3>
          <p>{{ show.date }} · {{ show.time }} · {{ hall(show.hallId) }}</p>
          <b
            >{{ showOrders.length }} active orders · {{ paidCount }} paid via
            checkout</b
          >
        </div>
        <p>
          Pausing hides this showtime from new buyers. Existing holds can still
          be paid.
        </p>
        <Button
          v-if="show.sales === 'open'"
          icon="pi pi-pause"
          label="Pause sales"
          :disabled="changing"
          @click="run(() => setSales('paused'), 'Sales paused')"
        />
        <Button
          v-else-if="show.sales === 'paused'"
          icon="pi pi-play"
          label="Resume sales"
          :disabled="changing"
          @click="run(() => setSales('open'), 'Sales resumed')"
        />
        <p>
          Cancellation releases all seats and refunds demo payments. Imported
          orders are cancelled without creating payments.
        </p>
        <Button
          label="Cancel screening"
          icon="pi pi-times"
          outlined
          severity="danger"
          :disabled="changing"
          @click="cancelShow"
        />
      </div>
    </Dialog>
    <Dialog
      v-model:visible="visible"
      modal
      :draggable="false"
      :closable="!saving"
      :close-on-escape="!saving"
      :header="(draft.id ? 'Edit ' : 'Add ') + label"
      class="editor"
    >
      <form
        v-if="fields"
        id="record-editor"
        class="stack editor-grid"
        @submit.prevent="submit"
      >
        <p
          class="span ledger-note"
          v-if="tab === 'sessions' && historyIds.has(draft.id)"
        >
          The original screening stays in the order history. Saving creates a
          replacement with these details.
        </p>
        <label
          v-for="[key, name, type, min, max, step] of fields"
          :key="key"
          :class="{
            span: [
              'name',
              'description',
              'movieId',
              'title',
              'price',
              'text',
            ].includes(key),
          }"
          >{{ name }}
          <Select
            v-if="Array.isArray(type)"
            v-model="draft[key]"
            :options="type"
            :show-clear="tab === 'news'"
            :option-label="
              key === 'movieId'
                ? 'title'
                : key.endsWith('Id')
                  ? 'name'
                  : undefined
            "
            :option-value="key.endsWith('Id') ? 'id' : undefined"
            :aria-label="name"
            placeholder="Select"
          />
          <Textarea
            v-else-if="type === 'textarea'"
            v-model="draft[key]"
            required
            rows="3"
            maxlength="1000"
          />
          <input
            v-else-if="type === 'number'"
            type="number"
            v-model.number="draft[key]"
            :min="min"
            :max="max"
            :step="step || 1"
            required
          />
          <InputText
            v-else
            v-model="draft[key]"
            :type="type || 'text'"
            required
            maxlength="120"
          />
        </label>
        <label class="span upload" v-if="tab === 'movies'"
          >Poster (optional, up to 250 KB)
          <input
            type="file"
            accept="image/jpeg,image/webp,image/png"
            @change="choosePoster"
          />
          <img
            v-if="art(draft.art)"
            :src="art(draft.art)"
            width="74"
            alt="Poster preview"
          />
        </label>
      </form>
      <template #footer>
        <div class="editor-actions row">
          <p class="error" role="alert" v-if="error">{{ error }}</p>
          <Button
            type="button"
            label="Cancel"
            outlined
            :disabled="saving"
            @click="visible = false"
          />
          <Button
            :disabled="reading || saving"
            :loading="saving"
            label="Save"
            type="submit"
            form="record-editor"
          />
        </div>
      </template>
    </Dialog>
  </div>
</template>
<style scoped>
.sales-panel p,
.ledger-note {
  font-size: 14px;
  color: var(--muted);
}
.ledger-note {
  margin-bottom: 18px;
}
.sales-overview {
  padding: 18px;
  border-radius: 14px;
  background: var(--tint);
}
.sales-overview b {
  display: block;
  margin-top: 8px;
  font-size: 13px;
  color: var(--accent);
}
.request-banner {
  display: flex;
  align-items: center;
  gap: 10px;
  font-weight: 700;
  line-height: 1.4;
  border-radius: 14px;
  background: var(--tint);
  color: var(--accent);
  padding: 14px 18px;
  margin-bottom: 18px;
  text-align: left;
}
.request-reason {
  display: grid;
  gap: 4px;
  max-width: 180px;
  text-align: left;
  font-size: 12px;
  white-space: normal;
  overflow-wrap: anywhere;
}
.request-reason b {
  color: var(--gold);
}
.request-reason button {
  justify-self: start;
}
.entry-done {
  color: var(--green);
}
.tools:has(.request-reason),
.session-tools {
  flex-wrap: wrap;
  gap: 8px;
}
.manage-screening {
  font-size: 13px;
}
</style>
