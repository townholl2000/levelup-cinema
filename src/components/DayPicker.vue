<script setup>
import { nextTick, onMounted, onBeforeUnmount, ref, watch } from "vue";
import { day } from "../store";
import { date, dateLabel } from "../data";
const props = defineProps({ dates: { type: Array, required: true } });
const selected = defineModel();
const viewport = ref(null),
  prev = ref(false),
  next = ref(false);
function label(d) {
  const parsed = new Date(d + "T12:00:00");
  return [
    d === day.value
      ? "Today"
      : d === date(1)
        ? "Tomorrow"
        : parsed.toLocaleString("en-GB", { weekday: "short" }),
    parsed.toLocaleString("en-GB", { day: "numeric", month: "short" }),
  ];
}
function update() {
  const el = viewport.value;
  if (!el) return;
  prev.value = el.scrollLeft > 1;
  next.value = el.clientWidth + el.scrollLeft < el.scrollWidth - 1;
}
function move(direction) {
  const el = viewport.value;
  el.scrollBy({
    left: direction * el.clientWidth * 0.8,
    behavior: matchMedia("(prefers-reduced-motion:reduce)").matches
      ? "instant"
      : "smooth",
  });
}
async function reveal() {
  await nextTick();
  const el = viewport.value,
    button = el?.querySelector("[aria-pressed=true]");
  if (!button) return;
  const left = button.offsetLeft,
    right = left + button.offsetWidth;
  if (left < el.scrollLeft) el.scrollLeft = left;
  if (right > el.clientWidth + el.scrollLeft)
    el.scrollLeft = right - el.clientWidth;
  update();
}
const observer = new ResizeObserver(reveal);
onMounted(() => {
  observer.observe(viewport.value);
  reveal();
});
onBeforeUnmount(() => observer.disconnect());
watch([selected, () => props.dates.join(",")], reveal);
</script>
<template>
  <div class="calendar-strip" role="group" aria-label="Screening date">
    <button
      class="pan"
      aria-label="Earlier dates"
      :disabled="!prev"
      @click="move(-1)"
    >
      <i aria-hidden="true" class="pi pi-chevron-left" />
    </button>
    <div class="calendar-track" ref="viewport" @scroll.passive="update">
      <button
        v-for="d of dates"
        :key="d"
        :aria-label="dateLabel(d)"
        :aria-pressed="selected === d"
        @click="selected = d"
      >
        <span>{{ label(d)[0] }}</span><b>{{ label(d)[1] }}</b>
      </button>
    </div>
    <button
      class="pan"
      aria-label="Later dates"
      :disabled="!next"
      @click="move(1)"
    >
      <i aria-hidden="true" class="pi pi-chevron-right" />
    </button>
  </div>
</template>
<style scoped>
.calendar-strip {
  display: flex;
  align-items: stretch;
  gap: 10px;
  margin: 19px 0;
  color: var(--fg);
}
.calendar-track {
  overflow: auto;
  display: flex;
  position: relative;
  gap: 9px;
  scrollbar-width: none;
  flex: 1;
}
.calendar-track::-webkit-scrollbar {
  display: none;
}
.calendar-track button,
.calendar-strip .pan {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--sm);
  text-align: center;
}
.calendar-track button {
  padding: 13px 5px;
  min-width: 88px;
  flex: 1 0 calc((100% - 36px) / 5);
  font-size: 15px;
}
@media (min-width: 1100px) {
  .programme .calendar-track button {
    flex-basis: calc((100% - 90px) / 11);
  }
}
button span {
  display: block;
  font-size: 12px;
  font-weight: 650;
  color: var(--muted);
  margin-bottom: 3px;
}
.calendar-strip .pan {
  width: 32px;
  min-width: 25px;
  padding: 0;
}
.pan i {
  font-size: 13px;
}
.calendar-track button:hover,
.calendar-strip .pan:enabled:hover {
  border-color: var(--accent);
}
.calendar-track :focus-visible {
  outline-offset: -3px;
}
.calendar-track [aria-pressed="true"] {
  background: linear-gradient(130deg, #8b5cf6, #7342e9);
  border-color: var(--purple);
  color: #fff;
}
[aria-pressed="true"] span {
  color: #eee7ff;
}
.calendar-strip .pan:disabled {
  opacity: 0.3;
}
@media (max-width: 560px) {
  .calendar-strip,
  .calendar-track {
    gap: 6px;
  }
  .calendar-strip .pan {
    width: 32px;
  }
  .calendar-track button {
    flex-basis: calc((100% - 12px) / 3);
    min-width: 72px;
    padding: 8px 3px;
    font-size: 14px;
  }
  .calendar-track span {
    font-size: 11px;
  }
}
</style>
