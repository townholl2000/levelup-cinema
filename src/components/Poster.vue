<script setup>
import { art } from "../data";
defineProps({ movie: Object });
</script>
<template>
  <div class="poster">
    <img
      v-if="art(movie.art)"
      :src="art(movie.art)"
      :alt="movie.title"
      loading="lazy"
    /><strong v-else>{{ movie.title }}</strong
    ><slot />
  </div>
</template>
