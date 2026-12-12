<script setup>
defineProps({ path: String });
</script>
<template>
  <div class="wrap page loading" role="status" aria-label="Loading">
    <div
      class="skeleton"
      :class="path === '/' ? 'loading-hero' : 'loading-title'"
    ></div>
    <div v-if="path === '/movies'" class="loading-search skeleton"></div>
    <div v-if="path === '/' || path === '/movies'" class="grid">
      <div v-for="i in 6" :key="i" class="poster skeleton"></div>
    </div>
    <template v-else
      ><div v-for="i in 4" :key="i" class="loading-line skeleton"
    /></template>
  </div>
</template>
