<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, type HudPreviewRequest } from '../lib/api'
import { explain } from '../lib/errors'

/**
 * Live HUD preview: the backend draws the real HUD on a frame of the video,
 * so what is shown here is what the final video will look like.
 */
const props = defineProps<{ jobId: string; request: HudPreviewRequest | null; width: number; height: number }>()
const scene = defineModel<'rally' | 'point'>('scene', { default: 'rally' })
const { t } = useI18n()

const src = ref('')
const loading = ref(false)
/** why the last preview could not be drawn (the error as it came: `explain` says it in words) */
const error = ref<unknown>(null)
const firstLoad = ref(true)
let timer: number | undefined
let ctrl: AbortController | null = null

async function refresh() {
  if (!props.request) return
  ctrl?.abort()
  const c = new AbortController()
  ctrl = c
  loading.value = true
  try {
    const blob = await api.hudPreview(props.jobId, { ...props.request, scene: scene.value }, c.signal)
    if (c.signal.aborted) return
    const url = URL.createObjectURL(blob)
    if (src.value) URL.revokeObjectURL(src.value)
    src.value = url
    error.value = null
    firstLoad.value = false
  } catch (e) {
    if ((e as Error).name !== 'AbortError') error.value = e
  } finally {
    if (ctrl === c) loading.value = false
  }
}

watch(
  () => [props.request, scene.value],
  () => {
    clearTimeout(timer)
    timer = window.setTimeout(refresh, 120)
  },
  { deep: true, immediate: true },
)
onBeforeUnmount(() => {
  ctrl?.abort()
  clearTimeout(timer)
  if (src.value) URL.revokeObjectURL(src.value)
})
</script>

<template>
  <div class="hud-preview">
    <div class="frame" :style="{ aspectRatio: `${width} / ${height}` }">
      <img v-if="src" :src="src" :alt="t('hud.previewAlt')" />
      <div v-if="loading && firstLoad" class="overlay">
        <span class="spinner" />
        <span class="small">{{ t('hud.previewFirst') }}</span>
      </div>
      <span v-else-if="loading" class="busy" :title="t('hud.previewBusy')" />
      <div v-if="error && !src" class="overlay error">{{ explain(error, t).text }}</div>
    </div>
    <div class="bar">
      <div class="seg" role="radiogroup" :aria-label="t('hud.scene')">
        <button :class="{ on: scene === 'rally' }" @click="scene = 'rally'">{{ t('hud.sceneRally') }}</button>
        <button :class="{ on: scene === 'point' }" @click="scene = 'point'">{{ t('hud.scenePoint') }}</button>
      </div>
      <span class="small muted">{{ t('hud.previewNote') }}</span>
    </div>
  </div>
</template>

<style scoped>
.hud-preview {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.frame {
  position: relative;
  width: 100%;
  background: #000;
  border-radius: var(--radius);
  overflow: hidden;
}
.frame img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: contain;
}
.overlay {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  background: rgba(5, 10, 16, 0.7);
  text-align: center;
  padding: 20px;
}
.overlay.error {
  color: #ffc9cb;
}
.spinner,
.busy {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  border: 3px solid rgba(79, 216, 255, 0.25);
  border-top-color: var(--accent);
  animation: spin 0.8s linear infinite;
}
.busy {
  position: absolute;
  right: 12px;
  bottom: 12px;
  width: 18px;
  height: 18px;
  border-width: 2px;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
.bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 14px;
}
</style>
