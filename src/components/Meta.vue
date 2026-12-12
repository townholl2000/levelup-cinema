<script setup>
import { duration } from "../data";
import { genre } from "../store";
defineProps({ movie: Object });
</script>
<template>
  <div class="meta">
    <b
      ><i class="pi pi-star-fill" aria-hidden="true" />{{
        movie.rating.toFixed(1)
      }}</b
    >
    <span>{{ genre(movie) }}</span><span>{{ movie.year }}</span
    ><span>{{ duration(movie.duration) }}</span>
    <small>{{ movie.age }}</small>
  </div>
</template>
