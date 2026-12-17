<script setup>
import ToolsEmbed from "@/components/ToolsEmbed.vue"

definePageMeta({
  layout: "nomenu",
})
</script>

<template>
  <ToolsEmbed
    path="/fide-registration"
    title="FIDE Tournament Registration"
    :min-height="900"
  />
</template>
