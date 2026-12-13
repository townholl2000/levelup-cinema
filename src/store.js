import { computed, ref } from "vue";
import { me, admin, db, refresh, mutate, serverNow } from "./auth";
import { date, start } from "./data";
export { me, admin, db, refresh };
export const now = ref(serverNow());
const lookups = new Map();
export function byId(table, id) {
  if (!lookups.has(table))
    lookups.set(
      table,
      computed(() => new Map(db[table].map((x) => [x.id, x]))),
    );
  return lookups.get(table).value.get(Number(id));
}
export const theme = ref("dark");
try {
  theme.value =
    localStorage.getItem("cinny.theme") ||
    localStorage.getItem("levelup.theme") ||
    "dark";
} catch {}
export const day = computed(() => {
  void now.value;
  return date();
});
setInterval(() => (now.value = serverNow()), 15000);
export const upcoming = computed(() =>
  db.sessions
    .filter((s) => s.sales === "open" && start(s) > now.value)
    .sort((a, b) => start(a) - start(b)),
);
export const genre = (m) => byId("genres", m.genreId)?.name;
export const reserved = (id) =>
  db.occupied.find((s) => s.id === id)?.labels || [];
export const seats = (h) =>
  Array.from({ length: h.rows }, (_, r) =>
    Array.from(
      { length: h.columns },
      (_, c) => String.fromCharCode(65 + r) + (c + 1),
    ),
  );
export const myBookings = computed(() =>
  db.bookings.filter((b) => b.userId === me.value?.id).reverse(),
);
export const filmReviews = (id) =>
  db.reviews.filter((r) => r.movieId === id).reverse();
export const average = (list) =>
  list.length
    ? (list.reduce((n, r) => n + r.rating, 0) / list.length).toFixed(1)
    : "—";

export const book = (sessionId, seats, offer) =>
  mutate("bookings", "POST", { sessionId, seats, offer });
export const status = (id, status) =>
  mutate("bookings/" + id, "PATCH", { status });
export const review = (id, rating, text) =>
  mutate("movies/" + id + "/review", "PUT", { rating, text });
export const remove = (table, id) =>
  mutate(
    (table === "reviews" ? "" : "admin/catalog/") + table + "/" + id,
    "DELETE",
  );
export const upsert = (table, row) =>
  mutate(
    "admin/catalog/" + table + (row.id ? "/" + row.id : ""),
    row.id ? "PUT" : "POST",
    row,
  );
