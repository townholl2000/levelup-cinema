import { computed, shallowRef, reactive, ref } from "vue";
export const me = shallowRef(null);
export const admin = computed(() => me.value?.role === "admin");
export const db = reactive({
  holdLimit: 8,
  movies: [],
  users: [],
  genres: [],
  halls: [],
  sessions: [],
  bookings: [],
  payments: [],
  reviews: [],
  news: [],
  occupied: [],
});
export const paymentChecks = reactive(new Map());
export const connectionError = ref("");
export async function api(path, options = {}) {
  const res = await fetch("/api/" + path, {
    ...options,
    headers: { "Content-Type": "application/json", "X-Cinny": "1" },
    cache: "no-store",
  });
  const result = await res.json().catch(() => null);
  if (!res.ok || !result) {
    if (res.status === 401 && me.value) me.value = null;
    const e = Error(result?.error || "Cannot reach the cinema server.");
    e.status = res.status;
    throw e;
  }
  return result;
}
let revision = 0,
  expiryTimer;
export const clockOffset = ref(0);
export const serverNow = () => Date.now() + clockOffset.value;
export async function refresh() {
  const id = ++revision;
  try {
    const { me: profile, ...state } = await api("state");
    if (id !== revision) return;
    clockOffset.value = state.serverTime - Date.now();
    clearTimeout(expiryTimer);
    if (state.nextExpiry)
      expiryTimer = setTimeout(
        () => refresh().catch(() => {}),
        Math.max(250, state.nextExpiry - serverNow() + 100),
      );
    for (const [id, check] of paymentChecks) {
      const order = state.bookings.find((b) => b.id === id);
      if (!order || order.status !== "pending" || check.user !== profile?.id)
        paymentChecks.delete(id);
    }
    Object.assign(db, state);
    me.value = profile;
    connectionError.value = "";
  } catch (e) {
    if (id === revision)
      connectionError.value =
        "Connection lost. Make sure the Cinny server is running.";
    throw e;
  }
}
export async function mutate(path, method, payload = {}) {
  let result;
  try {
    result = await api(path, { method, body: JSON.stringify(payload) });
  } catch (e) {
    if (e.status === 409 || e.status === 401) await refresh();
    throw e;
  }
  await refresh();
  return result;
}
export const ready = refresh().catch(() => {});
export function logout() {
  return mutate("auth/logout", "POST");
}
export async function account(mode, { name, email, password }) {
  if (mode === "profile") {
    await mutate("auth/profile", "PATCH", { name, email });
    return "Profile saved.";
  }
  await mutate("auth/" + mode, "POST", { name, email, password });
}
