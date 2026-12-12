import { createApp, watchEffect } from "vue";
import PrimeVue from "primevue/config";
import Aura from "@primeuix/themes/aura";
import { definePreset } from "@primeuix/themes";
import ToastService from "primevue/toastservice";
import ConfirmationService from "primevue/confirmationservice";
import Button from "primevue/button";
import Select from "primevue/select";
import InputText from "primevue/inputtext";
import Dialog from "primevue/dialog";
import "primeicons/primeicons.css";
import "@fontsource-variable/manrope";
import "./style.css";
import App from "./App.vue";
import router from "./router";
import { theme } from "./store";
const primary = Object.fromEntries(
  [50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950].map((n) => [
    n,
    "{violet." + n + "}",
  ]),
);
const Cinema = definePreset(Aura, { semantic: { primary } });
watchEffect(() => {
  document.documentElement.classList.toggle("app-dark", theme.value === "dark");
  document.querySelector('meta[name="theme-color"]').content =
    theme.value === "dark" ? "#09090f" : "#f7f7fb";
  try {
    localStorage.setItem("levelup.theme", theme.value);
  } catch {}
});
const app = createApp(App);
for (const [name, component] of Object.entries({
  Button,
  Select,
  InputText,
  Dialog,
}))
  app.component(name, component);
app
  .use(router)
  .use(PrimeVue, {
    theme: {
      preset: Cinema,
      options: { darkModeSelector: ".app-dark", cssLayer: true },
    },
  })
  .use(ToastService)
  .use(ConfirmationService)
  .mount("#app");
