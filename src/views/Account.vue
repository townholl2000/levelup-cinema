<script setup>
import ChangePassword from "../components/ChangePassword.vue";
import { computed, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { account, admin, me, logout, db } from "../auth";
import { myBookings, genre } from "../store";
import { art, duration } from "../data";
const route = useRoute(),
  router = useRouter(),
  toast = useToast();
const mode = route.path.slice(1),
  profile = mode === "profile",
  register = mode === "register";
const title = {
  profile: "My Profile",
  register: "Create Account",
  login: "Sign In",
}[mode];
const suggested = computed(() =>
  db.movies.find((m) => m.art === (register ? "spider" : "blade")),
);
const reveal = ref(false);
const pendingCount = computed(
  () => myBookings.value.filter((b) => b.status === "pending").length,
);
function clearMessages() {
  success.value = error.value = "";
}
const fields = reactive({
  name: me.value?.name || "",
  email: me.value?.email || "",
  password: "",
});
const error = ref(""),
  busy = ref(false),
  success = ref("");
const next = computed(() =>
  typeof route.query.next === "string" &&
  /^\/(movie\/\d+|tickets|profile)(\?|$)/.test(route.query.next)
    ? route.query.next
    : "/",
);
async function submit() {
  if (busy.value) return;
  if (mode !== "login" && fields.name.trim().length < 2) {
    error.value = "Enter a name with at least two characters.";
    return;
  }
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(fields.email.trim())) {
    error.value = "Enter a valid email address.";
    return;
  }
  busy.value = true;
  success.value = error.value = "";
  try {
    const notice = await account(mode, fields);
    if (profile) {
      success.value = notice;
      return;
    }
    if (notice) toast.add({ severity: "warn", summary: notice, life: 4500 });
    await router.replace(admin.value ? "/admin" : next.value);
  } catch (e) {
    error.value = e.message;
  } finally {
    busy.value = false;
    fields.password = "";
  }
}
async function leave() {
  busy.value = true;
  try {
    await logout();
    await router.replace("/");
  } catch (e) {
    error.value = e.message;
  } finally {
    busy.value = false;
  }
}
</script>
<template>
  <section class="wrap page auth" :class="{ profile }">
    <div class="account-layout">
      <div class="artwork" v-if="!profile">
        <img
          :src="art(register ? 'spider-bg' : 'blade-bg')"
          :class="{ registration: register }"
          alt=""
        />
        <div v-if="suggested" class="caption">
          <span>Cinny <i class="pi pi-circle-fill" /> Almaty</span>
          <h2>{{ suggested.title }}</h2>
          <span
            >{{ suggested.year }} · {{ genre(suggested) }} ·
            {{ duration(suggested.duration) }}</span
          >
        </div>
      </div>
      <aside v-else class="profile-card">
        <div class="identity">
          <b class="avatar">{{ me?.name?.[0].toUpperCase() }}</b>
          <div>
            <h2>{{ me?.name }}</h2>
            <small>{{ admin ? "Administrator" : "Viewer" }} · Almaty</small>
          </div>
        </div>
        <div v-if="!admin" class="profile-stats">
          <div>
            <span>{{ myBookings.length }}</span>Bookings
          </div>
          <div>
            <span>{{ pendingCount }}</span>Pending
          </div>
        </div>
        <RouterLink class="btn ghost" :to="admin ? '/admin' : '/tickets'"
          ><i :class="admin ? 'pi pi-th-large' : 'pi pi-ticket'" />{{
            admin ? "Admin Panel" : "My Tickets"
          }}<i class="pi pi-arrow-right"
        /></RouterLink>
        <button class="link" :disabled="busy" @click="leave">
          <i class="pi pi-sign-out" />Sign out
        </button>
      </aside>
      <div class="form-side">
        <div class="eyebrow">
          {{ profile ? "Account settings" : "Cinny" }}
        </div>
        <h1>{{ title }}</h1>
        <p class="intro">
          {{
            profile
              ? "Update the details you use to sign in."
              : next.includes("session=")
                ? "Your seat selection will be restored after you sign in."
                : register
                  ? "Create a profile to book seats and manage your tickets."
                  : "Sign in to book seats and view your tickets."
          }}
        </p>
        <form class="stack" @submit.prevent="submit">
          <label v-if="profile || register"
            >Full name
            <InputText
              required
              minlength="2"
              maxlength="64"
              autocomplete="name"
              placeholder="Your full name"
              v-model="fields.name"
              @input="clearMessages"
            />
          </label>
          <label
            >Email<InputText
              type="email"
              autocomplete="email"
              required
              maxlength="128"
              placeholder="you@example.com"
              v-model="fields.email"
              @input="clearMessages"
          /></label>
          <div v-if="!profile" class="password">
            <label
              >Password
              <InputText
                :type="reveal ? 'text' : 'password'"
                :autocomplete="register ? 'new-password' : 'current-password'"
                required
                :minlength="register ? 8 : 1"
                maxlength="128"
                :placeholder="
                  register ? 'At least 8 characters' : 'Enter password'
                "
                v-model="fields.password"
                @input="clearMessages"
              />
            </label>
            <button
              class="icon"
              type="button"
              @click="reveal = !reveal"
              :aria-pressed="reveal"
              :aria-label="reveal ? 'Hide password' : 'Show password'"
            >
              <i :class="'pi pi-eye' + (reveal ? '-slash' : '')" />
            </button>
          </div>
          <p v-if="error" class="error" role="alert">{{ error }}</p>
          <p v-if="success" class="success" role="status">{{ success }}</p>
          <Button
            type="submit"
            :label="profile ? 'Save changes' : title"
            :icon="profile ? 'pi pi-check' : 'pi pi-arrow-right'"
            icon-pos="right"
            :loading="busy"
            :disabled="busy"
          />
        </form>
        <ChangePassword v-if="profile" />
        <div class="alternate-action" v-if="!profile">
          {{ register ? "Already registered?" : "New to Cinny?" }}
          <RouterLink
            class="link"
            :to="{
              path: register ? '/login' : '/register',
              query: route.query,
            }"
            >{{ register ? "Sign In" : "Create Account" }}</RouterLink
          >
        </div>
        <small class="local-note"
          ><i class="pi pi-lock" /> Cinema demo · Use test details only</small
        >
      </div>
    </div>
  </section>
</template>
<style scoped>
.auth {
  max-width: 1180px;
  min-height: calc(100svh - var(--nav));
  display: grid;
  align-items: center;
  padding-block: 48px 64px;
}
.account-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr);
  border: 1px solid var(--line);
  border-radius: var(--lg);
  background: var(--surface);
  box-shadow: var(--float);
  overflow: hidden;
}
.artwork {
  isolation: isolate;
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: end;
  min-height: 590px;
  padding: clamp(24px, 3vw, 56px);
  color: white;
  background: #171320;
}
.artwork:after,
.artwork img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center 50%;
  z-index: -1;
}
.artwork img.registration {
  object-position: 67% center;
}
.artwork:after {
  content: "";
  background: linear-gradient(transparent 40%, #08081219 50%, #080812ed 100%);
}
.caption span {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #eeeaf9;
  font-size: 14px;
  font-weight: 650;
}
.caption .pi {
  font-size: 4px;
}
.caption h2 {
  font-size: clamp(30px, 3vw, 52px);
  line-height: 1.08;
  margin: 10px 0 16px;
  max-width: 15em;
}
.form-side {
  width: 100%;
  max-width: 540px;
  justify-self: center;
  align-self: center;
  padding: clamp(32px, 4vw, 72px);
}
h1 {
  font-size: clamp(34px, 3vw, 48px);
  line-height: 1.12;
}
.intro {
  margin: 12px 0 26px;
  font-size: 15px;
}
.password {
  position: relative;
}
.password .icon {
  position: absolute;
  right: 6px;
  bottom: 5px;
  color: var(--muted);
}
.stack input {
  background: var(--bg);
  min-height: 52px;
}
.password input {
  padding-right: 52px;
}
.stack .p-button {
  margin-top: 6px;
  min-height: 52px;
  font-size: 16px;
}
.alternate-action,
.local-note {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 7px;
  color: var(--muted);
}
.alternate-action {
  font-size: 14px;
  margin-top: 22px;
}
.local-note {
  font-size: 12px;
  margin-top: 26px;
}
.local-note .pi {
  font-size: 12px;
}
.profile {
  max-width: 990px;
}
.profile .account-layout {
  grid-template-columns: 0.8fr 1.2fr;
  align-items: start;
  background: none;
  box-shadow: none;
  border: 0;
  gap: 32px;
  overflow: visible;
}
.profile-card,
.profile .form-side {
  padding: 36px;
  border: 1px solid var(--line);
  background: var(--surface);
  border-radius: var(--lg);
  max-width: none;
}
.profile-card {
  display: flex;
  flex-direction: column;
  gap: 24px;
}
.identity {
  display: flex;
  align-items: center;
  gap: 16px;
}
.identity > div {
  min-width: 0;
}
.identity h2 {
  font-size: 22px;
  margin-bottom: 4px;
}
.avatar {
  width: 60px;
  height: 60px;
  font-size: 24px;
}
.profile-stats {
  display: grid;
  grid-template-columns: 1fr 1fr;
  font-size: 13px;
  color: var(--muted);
  padding-block: 18px;
  border-block: 1px solid var(--line);
}
.profile-stats span {
  display: block;
  color: var(--fg);
  font-size: 26px;
  letter-spacing: -0.05em;
  font-weight: 800;
}
.profile-card .btn {
  background: var(--tint);
  color: var(--accent);
  font-size: 14px;
}
.profile-card .btn i:last-child {
  margin-left: auto;
}
.profile-card .link {
  align-self: start;
  color: var(--muted);
}
.profile-card .link:hover {
  color: var(--red);
}
@media (max-width: 980px) {
  .account-layout {
    grid-template-columns: 40% 60%;
  }
  .profile-card,
  .profile .form-side {
    padding: 24px;
  }
  .profile .account-layout {
    gap: 18px;
  }
  .avatar {
    width: 46px;
    height: 46px;
  }
  .identity h2 {
    font-size: 18px;
  }
}
@media (max-width: 740px) {
  .auth {
    padding: 16px 0 40px;
    min-height: 0;
  }
  .account-layout,
  .profile .account-layout {
    grid-template-columns: 100%;
  }
  .artwork {
    min-height: 0;
    height: clamp(136px, 21svh, 190px);
    padding: 20px;
  }
  .artwork img {
    object-position: center 57%;
  }
  .artwork img.registration {
    object-position: 59% 24%;
  }
  .caption h2 {
    font-size: 20px;
    margin: 0;
  }
  .caption span {
    display: none;
  }
  .form-side,
  .profile .form-side,
  .profile-card {
    padding: 24px 20px;
  }
  .intro {
    font-size: 14px;
    margin: 10px 0 20px;
  }
  .stack {
    gap: 15px;
  }
  .local-note {
    margin-top: 16px;
    font-size: 11px;
  }
  .alternate-action {
    margin-top: 18px;
    font-size: 13px;
  }
  h1 {
    font-size: 30px;
  }
  .eyebrow {
    font-size: 10px;
  }
  .profile-card {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 16px;
  }
  .identity,
  .profile-stats {
    grid-column: 1/-1;
  }
  .profile-stats {
    padding-block: 10px;
  }
  .profile-card .link {
    align-self: center;
    justify-self: end;
  }
  .profile-card .btn {
    min-height: 42px;
    font-size: 13px;
  }
}
</style>
