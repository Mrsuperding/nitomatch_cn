<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '../lib/api'
import { VERSION } from '../lib/site'
import { LANG_NAME, LANGS, setLang, type Lang } from '../i18n'

const { t, tm, locale } = useI18n()

interface ApiHealth {
  ok: boolean
  gpu: boolean
  device: string
  shuttle_model: boolean
}

const health = ref<ApiHealth | null>(null)
const network = ref<{ port: number; addresses: string[]; urls: string[] } | null>(null)
const busy = ref(false)

/** true when this page is open on the computer itself */
const local = ['localhost', '127.0.0.1', '::1', '[::1]'].includes(window.location.hostname)
const currentUrl = window.location.origin
const urls = computed(() => {
  if (!local) return [currentUrl]
  return network.value?.urls ?? []
})
const addHomeSteps = computed(() => tm('settings.addHomeSteps') as unknown as string[])

async function refresh() {
  busy.value = true
  try {
    const [h, n] = await Promise.all([api.health(), api.network()])
    health.value = h
    network.value = n
  } catch {
    health.value = null
    network.value = null
  } finally {
    busy.value = false
  }
}
onMounted(refresh)
</script>

<template>
  <main class="container settings">
    <header class="page-head">
      <p class="eyebrow">{{ t('settings.subtitle') }}</p>
      <h1>{{ t('settings.title') }}</h1>
    </header>

    <section class="group">
      <h2>{{ t('settings.language') }}</h2>
      <div class="list">
        <button
          v-for="l in LANGS"
          :key="l"
          type="button"
          class="row language-row"
          :aria-pressed="locale === l"
          @click="setLang(l as Lang)"
        >
          <span>{{ LANG_NAME[l] }}</span>
          <span v-if="locale === l" class="check" aria-hidden="true">✓</span>
        </button>
      </div>
      <p class="note">{{ t('settings.languageHint') }}</p>
    </section>

    <section class="group">
      <h2>{{ t('settings.phone') }}</h2>
      <div class="list">
        <div v-if="urls.length" class="row address-row">
          <span class="label">{{ t('settings.phoneUrl') }}</span>
          <div class="addresses">
            <code v-for="u in urls" :key="u">{{ u }}</code>
          </div>
        </div>
        <div v-else class="row">
          <span class="label">{{ t('settings.phoneUrl') }}</span>
          <span class="value">{{ t('settings.noLan') }}</span>
        </div>
        <div v-if="local" class="row">
          <span class="value">{{ t('settings.laptopUrl') }}</span>
        </div>
      </div>
      <p class="note">{{ t('settings.phoneHint') }}</p>
    </section>

    <section class="group">
      <h2>{{ t('settings.addHome') }}</h2>
      <div class="list steps">
        <div v-for="(s, i) in addHomeSteps" :key="i" class="row step">
          <span class="step-num">{{ i + 1 }}</span>
          <span>{{ s }}</span>
        </div>
      </div>
    </section>

    <section class="group">
      <h2>{{ t('settings.server') }}</h2>
      <div class="list">
        <div class="row">
          <span class="label">{{ t('settings.server') }}</span>
          <span class="status" :class="{ on: health }">
            <i aria-hidden="true" />
            {{ health ? t('settings.online') : t('settings.offline') }}
          </span>
        </div>
        <div v-if="health" class="row">
          <span class="label">{{ t('settings.device') }}</span>
          <span class="value">{{ health.device }}</span>
        </div>
        <div class="row">
          <span class="label">{{ t('settings.version') }}</span>
          <span class="value">{{ VERSION }}</span>
        </div>
        <button type="button" class="row refresh" :disabled="busy" @click="refresh">
          <span>{{ t('settings.refresh') }}</span>
          <span class="value">{{ health ? '✓' : '↻' }}</span>
        </button>
      </div>
      <p class="note">{{ t('settings.firewall') }}</p>
    </section>

    <section class="group">
      <div class="privacy">{{ t('settings.privacy') }}</div>
    </section>
  </main>
</template>

<style scoped>
.settings {
  max-width: 760px;
  padding-top: 28px;
}
.page-head {
  padding: 0 4px;
  margin-bottom: 22px;
}
.eyebrow {
  margin: 0 0 6px;
  color: var(--accent);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}
h1 {
  font-size: clamp(32px, 6vw, 44px);
  letter-spacing: -0.04em;
  line-height: 1.05;
}
.group {
  margin-top: 26px;
}
.group > h2 {
  margin: 0 16px 8px;
  color: var(--muted);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}
.list {
  overflow: hidden;
  border-radius: 18px;
  background: var(--panel);
}
.row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  min-height: 52px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--line);
  color: var(--text);
  font-size: 15px;
}
.row:last-child {
  border-bottom: 0;
}
button.row {
  width: 100%;
  background: none;
  border-left: 0;
  border-right: 0;
  border-top: 0;
  font: inherit;
  text-align: left;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}
button.row:active {
  background: rgba(255, 255, 255, 0.05);
}
button.row:disabled {
  opacity: 0.6;
  cursor: default;
}
.label {
  color: var(--muted);
  flex: none;
}
.value {
  min-width: 0;
  color: var(--muted);
  font-size: 13px;
  text-align: right;
  overflow-wrap: anywhere;
}
.check {
  color: var(--accent);
  font-size: 19px;
  font-weight: 700;
}
.addresses {
  display: grid;
  gap: 6px;
  justify-items: end;
  min-width: 0;
}
code {
  color: var(--text);
  font:
    500 13px/1.4 ui-monospace,
    SFMono-Regular,
    Menlo,
    Consolas,
    monospace;
  overflow-wrap: anywhere;
}
.address-row {
  align-items: flex-start;
}
.note {
  margin: 9px 16px 0;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
}
.steps .row {
  justify-content: flex-start;
}
.step-num {
  display: grid;
  place-items: center;
  flex: none;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: rgba(10, 132, 255, 0.16);
  color: var(--accent);
  font-size: 12px;
  font-weight: 700;
}
.status {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  color: var(--danger);
  font-size: 13px;
  font-weight: 600;
}
.status i {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: currentColor;
}
.status.on {
  color: var(--accent-2);
}
.privacy {
  padding: 16px;
  border-radius: 18px;
  background: var(--panel);
  color: var(--muted);
  font-size: 13px;
  line-height: 1.6;
}
@media (max-width: 640px) {
  .settings {
    padding-top: 20px;
  }
  .page-head {
    padding: 0;
  }
}
</style>
