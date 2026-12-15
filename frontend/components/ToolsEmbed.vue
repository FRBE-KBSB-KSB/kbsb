<script setup>
import { computed, onMounted, onUnmounted, ref } from "vue"
import { useRoute } from "vue-router"

const TOOLS_ORIGIN = "https://tools.kbsb.cloud"

const props = defineProps({
  path: {
    type: String,
    required: true,
  },
  title: {
    type: String,
    default: "KBSB Tool",
  },
  minHeight: {
    type: Number,
    default: 800,
  },
})

const route = useRoute()
const frameHeight = ref(props.minHeight)

const iframeSrc = computed(() => {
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
  if (qs) return `${TOOLS_ORIGIN}${props.path}?${qs}`
  const initial = typeof window !== "undefined" ? window.__kbsbInitialSearch || window.location.search || "" : ""
  return `${TOOLS_ORIGIN}${props.path}${initial}`
})

function onMessage(event) {
  if (event.origin !== TOOLS_ORIGIN) return
  const data = event.data
  if (!data || typeof data !== "object") return

  if (data.type === "kbsb-iframe-resize") {
    const nextHeight = Number(data.height)
    if (Number.isFinite(nextHeight) && nextHeight > 0) {
      frameHeight.value = Math.max(props.minHeight, Math.ceil(nextHeight))
      if (typeof window !== "undefined" && window.parent !== window) {
        window.parent.postMessage(
          { type: "kbsb-iframe-resize", height: frameHeight.value },
          "*"
        )
      }
    }
  } else if (data.type === "kbsb-scroll-to-top") {
    if (typeof window !== "undefined") {
      if (window.parent !== window) {
        window.parent.postMessage({ type: "kbsb-scroll-to-top" }, "*")
      } else {
        window.scrollTo({ top: 0, behavior: "smooth" })
      }
    }
  }
}

onMounted(() => {
  if (typeof window !== "undefined") {
    window.addEventListener("message", onMessage)
  }
})

onUnmounted(() => {
  if (typeof window !== "undefined") {
    window.removeEventListener("message", onMessage)
  }
})
</script>

<template>
  <div class="tools-embed-wrap">
    <iframe
      :src="iframeSrc"
      :title="title"
      :style="{ height: `${frameHeight}px` }"
      class="tools-embed-frame"
      loading="eager"
      referrerpolicy="strict-origin-when-cross-origin"
    />
  </div>
</template>

<style scoped>
.tools-embed-wrap {
  width: 100%;
  margin: 0;
  padding: 0;
  background: #ffffff;
}

.tools-embed-frame {
  display: block;
  width: 100%;
  border: 0;
  background: #ffffff;
}
</style>
