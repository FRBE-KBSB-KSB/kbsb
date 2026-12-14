<script setup>
import ToolsEmbed from "@/components/ToolsEmbed.vue"

definePageMeta({
  layout: "nomenu",
})
</script>

<template>
  <ToolsEmbed
    path="/tournament-registrations"
    title="Tournament Registrations"
    :min-height="850"
  />
</template>
