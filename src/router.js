import { ref } from "vue";
import { createRouter, createWebHashHistory } from "vue-router";
import { me, admin, ready, refresh, db } from "./auth";
import Home from "./views/Home.vue";
import Movies from "./views/Movies.vue";
const Movie = () => import("./views/Movie.vue");
import Tickets from "./views/Tickets.vue";
const Account = () => import("./views/Account.vue");
const News = () => import("./views/News.vue");
const router = createRouter({
  history: createWebHashHistory(),
  scrollBehavior: (to, from, saved) =>
    saved || (to.path === from.path ? false : { top: 0 }),
  routes: [
    { path: "/", component: Home },
    { path: "/movies", component: Movies },
    { path: "/movie/:id", component: Movie },
    { path: "/showtimes", component: () => import("./views/Showtimes.vue") },
    { path: "/news", component: News },
    { path: "/tickets", component: Tickets, meta: { private: true } },
    { path: "/profile", component: Account, meta: { private: true } },
    { path: "/login", component: Account },
    { path: "/register", component: Account },
    {
      path: "/admin/:section(dashboard|movies|genres|halls|sessions|bookings|payments|users|reviews|news|checkin)?",
      component: () => import("./views/Admin.vue"),
      meta: { private: true, admin: true },
    },
    { path: "/:pathMatch(.*)*", redirect: "/" },
  ],
});
export const pendingPath = ref("");
let delay;
function resetLoading() {
  clearTimeout(delay);
  pendingPath.value = "";
}
router.beforeEach(async (to, from) => {
  resetLoading();
  if (!from.matched.length) pendingPath.value = to.path;
  else if (to.path !== from.path)
    delay = setTimeout(() => (pendingPath.value = to.path), 140);
  await ready;
  if (from.path !== to.path && from.matched.length)
    await refresh().catch(() => {});
  if (to.meta.private && !me.value)
    return { path: "/login", query: { next: to.fullPath } };
  if (to.meta.admin && !admin.value) return "/";
  if (to.path === "/tickets" && admin.value) return "/admin/bookings";
  if (me.value && ["/register", "/login"].includes(to.path)) return "/profile";
});
router.afterEach((to, from, failure) => {
  resetLoading();
  if (failure) return;
  const section = to.params.section || to.path.split("/")[1] || "Home";
  const name =
    {
      movie:
        db.movies.find((m) => m.id === Number(to.params.id))?.title || "Movie",
      tickets: "My Tickets",
      login: "Sign In",
      register: "Create Account",
      admin: "Dashboard",
      checkin: "Ticket check",
    }[section] || section[0].toUpperCase() + section.slice(1);
  document.title = name + " · Cinny";
});
router.onError(resetLoading);
export default router;
