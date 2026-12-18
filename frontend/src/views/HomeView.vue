<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { api, fmtDuration, NO_ANSWER, type Job } from '../lib/api'

const { t, d } = useI18n()
const router = useRouter()
const jobs = ref<Job[]>([])
const dragging = ref(false)
const uploading = ref<number | null>(null)
const error = ref('')
const input = ref<HTMLInputElement>()
let timer: number | undefined
let soon: number | undefined

async function refresh() {
  try {
    jobs.value = await api.jobs()
  } catch {
    /* server offline: header shows it */
  }
  // an analysis that is stopping is gone within seconds: do not wait for the next round
  clearTimeout(soon)
  if (jobs.value.some((j) => j.cancelling)) soon = window.setTimeout(refresh, 1000)
}

async function handle(files: FileList | null | undefined) {
  const file = files?.[0]
  if (!file) return
  error.value = ''
  uploading.value = 0
  try {
    const job = await api.upload(file, (f) => (uploading.value = f))
    router.push({ name: 'setup', params: { id: job.id } })
  } catch (e) {
    // no answer at all: the server is not running (yet), which "network error" does not tell
    const msg = (e as Error).message
    error.value = msg === NO_ANSWER ? t('app.offlineHint') : t('home.uploadError', { msg })
  } finally {
    uploading.value = null
    if (input.value) input.value.value = ''
  }
}

function onDrop(e: DragEvent) {
  dragging.value = false
  handle(e.dataTransfer?.files)
}

function open(job: Job) {
  router.push({ name: job.status === 'uploaded' ? 'setup' : 'job', params: { id: job.id } })
}
function onCardKey(e: KeyboardEvent, job: Job) {
  if ((e.target as HTMLElement).tagName === 'ARTICLE') open(job)
}

const active = (job: Job) => job.status === 'queued' || job.status === 'processing'

async function remove(job: Job) {
  // the job being analysed is cancelled first, then deleted (the server does both)
  if (!confirm(t(job.status === 'processing' ? 'home.confirmDeleteRunning' : 'home.confirmDelete'))) return
  await api.remove(job.id).catch((e) => alert(e.message))
  refresh()
}

async function cancel(job: Job) {
  if (!confirm(t('home.confirmCancel', { name: job.filename }))) return
  await api.cancel(job.id).catch((e) => alert(e.message))
  refresh()
}

onMounted(() => {
  refresh()
  timer = window.setInterval(refresh, 3000)
})
onUnmounted(() => {
  clearInterval(timer)
  clearTimeout(soon)
})
</script>

<template>
  <main class="container home">
    <header class="home-head">
      <p class="kicker">{{ t('home.kicker') }}</p>
      <h1>{{ t('home.title') }}</h1>
      <p class="lead muted">{{ t('home.subtitle') }}</p>
    </header>

    <section
      class="upload"
      :class="{ dragging }"
      @dragover.prevent="dragging = true"
      @dragleave.prevent="dragging = false"
      @drop.prevent="onDrop"
    >
      <template v-if="uploading === null">
        <div class="upload-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" width="30" height="30">
            <path
              d="M12 16V4m0 0-5 5m5-5 5 5M4 20h16"
              fill="none"
              stroke="currentColor"
              stroke-width="1.9"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
        </div>
        <h2>{{ t('home.drop') }}</h2>
        <p class="upload-hint">{{ t('home.dropHint') }}</p>
        <button class="btn primary choose" @click="input?.click()">{{ t('home.browse') }}</button>
        <p class="formats">{{ t('home.formats') }}</p>
        <p class="phone-hint">
          <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true">
            <rect x="7" y="2.5" width="10" height="19" rx="2.5" fill="none" stroke="currentColor" stroke-width="1.5" />
            <path d="M10.5 18.5h3" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
          </svg>
          <span>{{ t('home.phoneHint') }}</span>
        </p>
        <input
          ref="input"
          type="file"
          accept="video/*"
          hidden
          @change="handle(($event.target as HTMLInputElement).files)"
        />
      </template>
      <template v-else>
        <div class="upload-icon busy" aria-hidden="true">
          <svg viewBox="0 0 24 24" width="30" height="30">
            <path
              d="M12 16V4m0 0-5 5m5-5 5 5M4 20h16"
              fill="none"
              stroke="currentColor"
              stroke-width="1.9"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
        </div>
        <h2>{{ t('home.uploading', { pct: Math.round(uploading * 100) }) }}</h2>
        <div class="progress wide"><div :style="{ width: `${uploading * 100}%` }" /></div>
        <p class="phone-hint">
          <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true">
            <rect x="7" y="2.5" width="10" height="19" rx="2.5" fill="none" stroke="currentColor" stroke-width="1.5" />
            <path d="M10.5 18.5h3" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
          </svg>
          <span>{{ t('home.phoneHint') }}</span>
        </p>
      </template>
      <div v-if="error" class="error-box">{{ error }}</div>
    </section>

    <section class="recent">
      <header class="section-head">
        <h2>{{ t('home.recent') }}</h2>
        <span v-if="jobs.length" class="count">{{ jobs.length }}</span>
      </header>
      <div v-if="!jobs.length" class="empty">
        <svg viewBox="0 0 64 64" width="42" height="42" aria-hidden="true">
          <rect x="8" y="16" width="48" height="32" rx="7" fill="none" stroke="currentColor" stroke-width="2" />
          <path d="M26 25.5v13l11-6.5-11-6.5Z" fill="currentColor" />
        </svg>
        <p>{{ t('home.empty') }}</p>
      </div>
      <div v-else class="jobs">
        <article
          v-for="job in jobs"
          :key="job.id"
          class="job-card"
          role="button"
          tabindex="0"
          :aria-label="job.filename"
          @click="open(job)"
          @keydown.enter="onCardKey($event, job)"
        >
          <div class="thumb">
            <img :src="api.thumbUrl(job.id)" alt="" loading="lazy" />
            <span class="badge" :class="job.status">{{
              t(`status.${job.cancelling ? 'cancelling' : job.status}`)
            }}</span>
            <div v-if="active(job)" class="progress thin">
              <div :style="{ width: `${job.progress * 100}%` }" />
            </div>
          </div>
          <div class="info">
            <div class="fname" :title="job.filename">{{ job.filename }}</div>
            <div class="meta">
              {{ d(new Date(job.created_at * 1000), { dateStyle: 'medium', timeStyle: 'short' } as any) }} ·
              {{ fmtDuration(job.meta.duration_s) }} · {{ job.meta.width }}×{{ job.meta.height }}
            </div>
          </div>
          <div class="card-actions">
            <button
              v-if="active(job)"
              type="button"
              class="icon-btn danger"
              :disabled="job.cancelling"
              :title="t('home.cancel')"
              :aria-label="t('home.cancel')"
              @click.stop="cancel(job)"
              @keydown.stop
            >
              <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
                <path
                  d="M7 7l10 10M17 7 7 17"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                />
              </svg>
            </button>
            <button
              type="button"
              class="icon-btn danger"
              :disabled="job.deleting"
              :title="t('home.delete')"
              :aria-label="t('home.delete')"
              @click.stop="remove(job)"
              @keydown.stop
            >
              <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
                <path
                  d="M5.5 7.5h13M9.5 7.5V5.5h5v2M7.5 7.5l.8 11h7.4l.8-11M10.5 11v5M13.5 11v5"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.7"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                />
              </svg>
            </button>
          </div>
        </article>
      </div>
    </section>
  </main>
</template>

<style scoped>
.home {
  max-width: 1180px;
  padding-top: 30px;
}
.home-head {
  max-width: 780px;
  margin-bottom: 24px;
  padding: 0 2px;
}
.home-head .kicker {
  margin: 0 0 8px;
  color: var(--accent);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
}
.home-head h1 {
  margin: 0 0 12px;
  font-size: clamp(32px, 5.5vw, 54px);
  line-height: 1.04;
  letter-spacing: -0.045em;
}
.lead {
  margin: 0;
  font-size: 17px;
  line-height: 1.55;
}
.upload {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 36px 20px 28px;
  text-align: center;
  border-radius: 28px;
  background: radial-gradient(500px 260px at 50% 0%, rgba(10, 132, 255, 0.2), transparent 70%), var(--panel);
  border: 1px solid rgba(255, 255, 255, 0.08);
  box-shadow: 0 26px 70px rgba(0, 0, 0, 0.34);
  transition:
    border-color 0.15s,
    background 0.15s;
}
.upload.dragging {
  border-color: var(--accent);
  background: radial-gradient(500px 260px at 50% 0%, rgba(10, 132, 255, 0.34), transparent 70%), var(--panel);
}
.upload-icon {
  display: grid;
  place-items: center;
  width: 62px;
  height: 62px;
  border-radius: 18px;
  background: rgba(10, 132, 255, 0.16);
  color: var(--accent);
}
.upload-icon.busy {
  animation: pulse 1.6s ease-in-out infinite;
}
@keyframes pulse {
  50% {
    opacity: 0.55;
  }
}
.upload h2 {
  margin: 2px 0 0;
  font-size: 22px;
  letter-spacing: -0.02em;
}
.upload-hint {
  max-width: 460px;
  margin: 0;
  color: var(--muted);
  font-size: 14px;
}
.choose {
  min-height: 50px;
  margin-top: 4px;
  padding: 0 28px;
  border-radius: 999px;
  font-size: 16px;
}
.formats {
  margin: 0;
  color: var(--dim);
  font-size: 12px;
}
.phone-hint {
  display: flex;
  align-items: flex-start;
  justify-content: center;
  gap: 7px;
  max-width: 540px;
  margin: 4px 0 0;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
}
.phone-hint svg {
  flex: none;
  margin-top: 1px;
}
/* what to do on an iPhone is of no use on the computer itself */
@media (hover: hover) and (pointer: fine) and (min-width: 761px) {
  .phone-hint {
    display: none;
  }
}
.progress.wide {
  width: min(420px, 100%);
}
.recent {
  margin-top: 34px;
}
.section-head {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-bottom: 12px;
  padding: 0 2px;
}
.section-head h2 {
  margin: 0;
  font-size: 21px;
  letter-spacing: -0.02em;
}
.count {
  display: inline-grid;
  place-items: center;
  min-width: 22px;
  height: 22px;
  padding: 0 7px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.1);
  color: var(--muted);
  font-size: 12px;
  font-weight: 700;
}
.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 34px 16px;
  border-radius: 22px;
  background: var(--panel);
  color: var(--dim);
}
.empty p {
  margin: 0;
  color: var(--muted);
  font-size: 14px;
}
.jobs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}
.job-card {
  display: grid;
  grid-template-columns: 132px minmax(0, 1fr) auto;
  gap: 14px;
  align-items: center;
  min-width: 0;
  padding: 11px;
  border-radius: 20px;
  background: var(--panel);
  border: 1px solid transparent;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transition:
    border-color 0.15s,
    transform 0.15s;
}
.job-card:hover {
  border-color: rgba(255, 255, 255, 0.12);
}
.job-card:active {
  transform: scale(0.992);
}
.job-card:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
.thumb {
  position: relative;
  overflow: hidden;
  aspect-ratio: 16 / 10;
  border-radius: 14px;
  background: #000;
}
.thumb img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.thumb .badge {
  position: absolute;
  top: 6px;
  left: 6px;
  padding: 2px 7px;
  font-size: 11px;
  background: rgba(0, 0, 0, 0.62);
  -webkit-backdrop-filter: blur(10px);
  backdrop-filter: blur(10px);
}
.progress.thin {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 4px;
  border: 0;
  border-radius: 0;
}
.info {
  min-width: 0;
}
.fname {
  margin-bottom: 4px;
  font-size: 15px;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.meta {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.45;
}
.card-actions {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.icon-btn {
  position: relative;
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: transparent;
  color: var(--muted);
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}
/* the finger lands on at least 44 x 44 px around the drawing, whatever the button's size */
.icon-btn::after {
  content: '';
  position: absolute;
  inset: -5px;
  border-radius: 50%;
}
.icon-btn:hover {
  background: rgba(255, 255, 255, 0.07);
}
.icon-btn.danger:hover {
  color: var(--danger);
}
.icon-btn:disabled {
  opacity: 0.4;
  cursor: default;
}
@media (max-width: 900px) {
  .jobs {
    grid-template-columns: 1fr;
  }
}
@media (max-width: 640px) {
  .home {
    padding-top: 22px;
  }
  .home-head h1 {
    font-size: 34px;
  }
  .lead {
    font-size: 15px;
  }
  .upload {
    padding: 28px 16px 22px;
    border-radius: 24px;
  }
  .upload h2 {
    font-size: 20px;
  }
  .job-card {
    grid-template-columns: 104px minmax(0, 1fr) auto;
    gap: 11px;
    padding: 9px;
    border-radius: 18px;
  }
  .thumb {
    border-radius: 12px;
  }
  .fname {
    font-size: 14px;
  }
  .meta {
    font-size: 12px;
  }
  .card-actions {
    flex-direction: row;
  }
  .icon-btn {
    width: 30px;
    height: 30px;
  }
  .icon-btn::after {
    inset: -7px;
  }
}
</style>
