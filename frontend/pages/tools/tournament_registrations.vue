<script setup>
import { computed, onMounted } from "vue"
import { useRoute } from "vue-router"

const TARGET_BASE = "https://tools.kbsb.cloud/tournament-registrations"

definePageMeta({
  layout: "nomenu",
})

useHead({
  script: [
    {
      innerHTML:
        'window.__kbsbInitialSearch=window.location.search||"";if(window.top===window.self){window.location.replace("https://tools.kbsb.cloud/tournament-registrations"+window.location.search+window.location.hash);}',
    },
  ],
})

const route = useRoute()

const targetUrl = computed(() => {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(route.query)) {
    if (Array.isArray(value)) {
      for (const item of value) {
        if (item !== null && item !== undefined) params.append(key, String(item))
      }
    } else if (value !== null && value !== undefined) {
      params.set(key, String(value))
    }
  }
  const qs = params.toString()
  if (qs) return `${TARGET_BASE}?${qs}`
  const initial = typeof window !== "undefined" ? window.__kbsbInitialSearch || window.location.search || "" : ""
  return `${TARGET_BASE}${initial}`
})

onMounted(() => {
  if (typeof window === "undefined") return
  const search = window.__kbsbInitialSearch || window.location.search || ""
  const dest = `${TARGET_BASE}${search}${window.location.hash || ""}`
  if (window.top === window.self) {
    window.location.replace(dest)
  }
})
</script>

<template>
  <div class="trnreg-redirect">
    <div class="trnreg-redirect-card">
      <h1>Tournament Registrations</h1>
      <p>
        This tool has moved to
        <strong>tools.kbsb.cloud</strong>.
      </p>
      <a :href="targetUrl" target="_top" rel="noopener" class="trnreg-redirect-btn">
        Open Tournament Registrations
      </a>
    </div>
  </div>
</template>

<style scoped>
.trnreg-redirect {
  min-height: 60vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px 16px;
  background: #ffffff;
  font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  color: #1f2328;
}

.trnreg-redirect-card {
  max-width: 480px;
  width: 100%;
  border: 1px solid #d0d7de;
  border-left: 4px solid #1b5e20;
  border-radius: 10px;
  padding: 24px;
  background: #ffffff;
  text-align: center;
}

.trnreg-redirect-card h1 {
  margin: 0 0 10px;
  font-size: 20px;
  color: #1b5e20;
}

.trnreg-redirect-card p {
  margin: 0 0 18px;
  font-size: 14px;
  color: #59636e;
}

.trnreg-redirect-btn {
  display: inline-block;
  padding: 10px 18px;
  border-radius: 6px;
  background: #1b5e20;
  color: #ffffff;
  font-size: 14px;
  font-weight: 600;
  text-decoration: none;
}

.trnreg-redirect-btn:hover {
  background: #2e7d32;
}
</style>
