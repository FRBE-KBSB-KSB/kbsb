<script setup>
useHead({
  script: [
    { innerHTML: 'window.__kbsbInitialSearch=window.location.search||"";' },
    { src: "/js/redirect.js?v=2" },
  ],
});
</script>

<template>
  <v-app>
    <v-main>
      <slot />
    </v-main>
  </v-app>
</template>
