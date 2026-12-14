<script setup>
import ToolsEmbed from "@/components/ToolsEmbed.vue"

definePageMeta({
  layout: "nomenu",
})
</script>

<template>
  <ToolsEmbed path="/elo-archive" title="National ELO Archive" :min-height="800" />
</template>
