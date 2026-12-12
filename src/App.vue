<script setup>
import { ref, watch, onMounted, onUnmounted, computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import Brand from "./components/Brand.vue";
import BookingDialog from "./components/BookingDialog.vue";
import LoadingPage from "./components/LoadingPage.vue";
import { booking } from "./booking";
import Toast from "primevue/toast";
import ConfirmDialog from "primevue/confirmdialog";
import { me, admin, theme, db, day } from "./store";
import { connectionError, refresh } from "./auth";
import { pendingPath } from "./router";
const router = useRouter(),
  route = useRoute();
const menu = ref(false),
  scrollY = ref(window.scrollY),
  burger = ref();
const navigation = computed(() => [
  ["/", "Home", "home"],
  ["/movies", "Movies", "video"],
  ["/showtimes", "Showtimes", "calendar"],
  ["/news", "News", "book"],
  admin.value
    ? ["/admin", "Admin Panel", "th-large"]
    : ["/tickets", "My Tickets", "ticket"],
]);
const transparent = computed(
  () =>
    !scrollY.value &&
    !menu.value &&
    !connectionError.value &&
    ((route.path === "/" && db.movies.length > 0) ||
      (route.path.startsWith("/movie/") &&
        db.movies.some((m) => m.id === Number(route.params.id)))),
);
function scroll() {
  scrollY.value = window.scrollY;
}
function escape() {
  if (menu.value) {
    menu.value = false;
    burger.value?.focus();
  }
}
function media(e) {
  if (e.matches) menu.value = false;
}
const desktop = matchMedia("(min-width: 1025px)");
onMounted(() => {
  window.addEventListener("scroll", scroll, { passive: true });
  desktop.addEventListener("change", media);
});
onUnmounted(() => {
  window.removeEventListener("scroll", scroll);
  desktop.removeEventListener("change", media);
});
watch(
  () => route.fullPath,
  () => {
    menu.value = false;
    booking.value = null;
  },
);
watch(me, (user) => {
  if (!user && route.meta.private) router.replace("/login");
});
watch(admin, (allowed) => {
  if (!allowed && route.meta.admin) router.replace("/");
});
function toTop() {
  window.scrollTo({
    top: 0,
    behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
      ? "instant"
      : "smooth",
  });
}
function search() {
  menu.value = false;
  if (route.path === "/movies")
    document.getElementById("catalog-search")?.focus();
  else router.push("/movies?search=1");
}
</script>
<template>
  <Toast position="bottom-right" /><ConfirmDialog /><BookingDialog
    v-if="booking"
  />
  <a class="skip" href="#main-content" @click.prevent="$refs.main.focus()"
    >Skip to content</a
  >
  <header
    class="mast"
    :class="{ overlay: transparent, 'desk-head': route.meta.admin }"
    @keydown.esc="escape"
    @focusout="
      (e) => {
        if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget))
          menu = false;
      }
    "
  >
    <div class="wrap bar">
      <Brand @click="menu = false" />
      <button
        v-if="!route.meta.admin"
        class="icon burger"
        ref="burger"
        @click="menu = !menu"
        :aria-expanded="menu"
        aria-controls="nav"
        aria-label="Navigation"
      >
        <i :class="'pi pi-' + (menu ? 'times' : 'bars')" />
      </button>
      <nav
        v-if="!route.meta.admin"
        id="nav"
        :class="{ open: menu }"
        aria-label="Main"
        @click="menu = false"
      >
        <RouterLink
          v-for="[path, label, icon] in navigation"
          :key="path"
          :to="path"
          :class="{
            'router-link-active':
              path === '/movies' && route.path.startsWith('/movie/'),
          }"
          ><i :class="'pi pi-' + icon" />{{ label }}</RouterLink
        >
        <span class="nav-location"><i class="pi pi-map-marker" />Almaty</span>
      </nav>
      <div v-else class="admin-title">Admin Panel</div>
      <div class="utilities row">
        <RouterLink v-if="route.meta.admin" to="/" class="return"
          ><i class="pi pi-arrow-up-right" />View cinema</RouterLink
        >
        <template v-else
          ><span class="location"><i class="pi pi-map-marker" />Almaty</span>
          <button class="icon" aria-label="Search movies" @click="search">
            <i class="pi pi-search" /></button
        ></template>
        <button
          class="icon"
          aria-label="Toggle theme"
          :title="theme === 'dark' ? 'Light mode' : 'Dark mode'"
          @click="theme = theme === 'dark' ? 'light' : 'dark'"
        >
          <i :class="'pi pi-' + (theme === 'dark' ? 'sun' : 'moon')" />
        </button>
        <RouterLink
          v-if="me"
          to="/profile"
          class="account"
          :aria-label="'My profile, ' + me.name"
          @click="menu = false"
          ><b class="avatar">{{ me.name[0].toUpperCase() }}</b
          ><span>{{ me.name.split(" ")[0] }}</span></RouterLink
        >
        <RouterLink v-else to="/login" class="btn sign" @click="menu = false"
          ><i class="pi pi-user" />Sign In</RouterLink
        >
      </div>
    </div>
  </header>
  <div v-if="menu" class="menu-shade" @click="menu = false" />
  <main ref="main" id="main-content" tabindex="-1" @click="menu = false">
    <div v-if="connectionError" class="wrap notice" role="alert">
      <i class="pi pi-exclamation-circle" />{{ connectionError }}
      <button class="link" @click="refresh().catch(() => {})">Retry</button>
    </div>
    <LoadingPage
      v-if="
        pendingPath &&
        ((!route.name && !route.matched.length) || pendingPath !== route.path)
      "
      :path="pendingPath"
    />
    <RouterView v-else v-slot="{ Component }"
      ><component :is="Component" :key="route.path" class="route-view"
    /></RouterView>
  </main>
  <footer v-if="!route.meta.admin" class="footer">
    <div class="wrap">
      <div class="split">
        <Brand />
        <nav aria-label="Footer">
          <RouterLink
            v-for="[path, label] of navigation"
            :key="path"
            :to="path"
            >{{ label }}</RouterLink
          >
        </nav>
        <RouterLink :to="me ? '/profile' : '/login'" class="link"
          >{{ me ? "My Profile" : "Sign In" }}<i class="pi pi-arrow-up-right"
        /></RouterLink>
      </div>
      <div class="split fine">
        <span>© {{ day.slice(0, 4) }} LevelUp Cinema · Almaty, Kazakhstan</span
        ><span>Sample screenings · Simulated payments only</span>
      </div>
    </div>
  </footer>
  <button
    v-if="scrollY > 650"
    class="top icon"
    @click="toTop"
    aria-label="Back to top"
  >
    <i class="pi pi-arrow-up" />
  </button>
</template>
