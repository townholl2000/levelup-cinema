<script setup>
import { seatsLeft } from "../booking";
import { money } from "../data";
import { byId } from "../store";
import { computed } from "vue";
const props = defineProps({ sessions: Array });
const availability = (left) =>
  left > 0 ? left + (left === 1 ? " seat left" : " seats left") : "Sold out";
const slots = computed(() =>
  props.sessions.map((session) => ({
    session,
    hall: byId("halls", session.hallId)?.name,
    left: seatsLeft(session),
  })),
);
defineEmits(["select"]);
</script>
<template>
  <div class="times">
    <button
      v-for="{ session: s, hall, left } in slots"
      :key="s.id"
      type="button"
      class="box slot"
      :disabled="left <= 0"
      :aria-label="
        [s.time, hall, money(s.price), availability(left)].join(', ')
      "
      @click="$emit('select', s)"
    >
      <strong>{{ s.time }}</strong><span class="accent">{{
        money(s.price)
      }}</span>
      <b>{{ hall }}</b><small>{{ availability(left) }}</small>
    </button>
  </div>
</template>
<style scoped>
button.slot {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  text-align: left;
  line-height: 1.35;
  background: var(--surface);
  column-gap: 8px;
  row-gap: 8px;
  align-items: center;
  padding: 13px 16px;
  width: 214px;
  max-width: 100%;
  min-width: 0;
  border-radius: 12px;
  font-variant-numeric: tabular-nums;
}
button.slot:hover:enabled {
  background: var(--tint);
  border-color: var(--accent);
  transform: translateY(-2px);
}
button.slot .accent,
button.slot small {
  text-align: right;
  overflow-wrap: anywhere;
}
.slot strong {
  font-size: 22px;
  font-weight: 800;
  letter-spacing: -0.035em;
}
.slot b {
  font-weight: 600;
  color: var(--muted);
  overflow-wrap: anywhere;
  font-size: 13px;
}
.slot small {
  font-size: 12px;
}
.slot .accent {
  font-weight: 700;
  font-size: 15px;
}
.times {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}
@media (max-width: 560px) {
  .times {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }
  button.slot {
    width: auto;
    padding: 11px 9px;
    min-width: 0;
    column-gap: 4px;
  }
  button.slot .accent,
  button.slot small {
    font-size: 11px;
  }
  .slot .accent {
    font-size: 12px;
  }
  .slot strong {
    font-size: 18px;
  }
}
@media (max-width: 359px) {
  .times {
    grid-template-columns: 1fr;
  }
}
.slot:disabled {
  background: var(--soft);
}
.slot:focus-visible {
  outline-offset: 2px;
}
</style>
