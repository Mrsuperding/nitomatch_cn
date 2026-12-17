<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { api } from './lib/api'
import { BETA } from './lib/site'
import { LANG_LABEL, LANGS, setLang, type Lang } from './i18n'

const { t, locale } = useI18n()
const route = useRoute()
const health = ref<{ gpu: boolean; device: string } | null>(null)
const offline = ref(false)

/** the two main sections of the app show the iPhone-style tab bar on a phone */
const tabPage = computed(() => route.name === 'home' || route.name === 'settings')
const section = computed(() => (route.name === 'settings' ? 'settings' : 'home'))

// The server takes several seconds to start (it loads PyTorch). Ask again until it answers,
// so that "server offline" does not stay on screen for good.
const RETRY_MS = 3000
let retry: number | undefined
async function checkServer() {
  clearTimeout(retry)
  try {
    health.value = await api.health()
    offline.value = false
  } catch {
    offline.value = true
    retry = window.setTimeout(checkServer, RETRY_MS)
  }
}
onMounted(checkServer)
onBeforeUnmount(() => clearTimeout(retry))
</script>

<template>
  <header class="app-bar">
    <div class="app-bar-inner">
      <RouterLink to="/badminton" class="brand" :aria-label="t('nav.home')">
        <svg viewBox="0 0 64 64" width="28" height="28" aria-hidden="true">
          <path
            d="M16 50 V20 L44 46 V24"
            fill="none"
            stroke="#0a84ff"
            stroke-width="6"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
          <circle cx="46" cy="13" r="6" fill="#30d158" />
        </svg>
        <span class="name">NITO<b>MATCH</b></span>
        <span v-if="BETA" class="beta">Beta</span>
      </RouterLink>

      <nav class="desktop-nav" :aria-label="t('nav.main')">
        <RouterLink to="/badminton" :class="{ on: section === 'home' }">{{ t('nav.analyses') }}</RouterLink>
        <RouterLink to="/settings" :class="{ on: section === 'settings' }">{{ t('nav.settings') }}</RouterLink>
      </nav>

      <div class="bar-right">
        <span
          class="server-pill"
          :class="{ offline, gpu: health?.gpu }"
          :title="health?.device || t('app.offlineHint')"
        >
          <i class="dot" aria-hidden="true" />
          <span class="server-text long">{{
            offline ? t('app.offline') : health ? (health.gpu ? t('app.gpu') : t('app.cpu')) : '…'
          }}</span>
          <span v-if="offline" class="server-text short">{{ t('settings.offline') }}</span>
        </span>
        <div class="seg lang-switch" role="group" :aria-label="t('app.language')">
          <button
            v-for="l in LANGS"
            :key="l"
            type="button"
            :class="{ on: locale === l }"
            :aria-pressed="locale === l"
            @click="setLang(l as Lang)"
          >
            {{ LANG_LABEL[l] }}
          </button>
        </div>
      </div>
    </div>
  </header>

  <div class="view" :class="{ 'has-tabbar': tabPage }">
    <RouterView />
  </div>

  <nav v-if="tabPage" class="tabbar" :aria-label="t('nav.main')">
    <RouterLink to="/badminton" class="tab" :class="{ on: section === 'home' }">
      <svg viewBox="0 0 24 24" width="23" height="23" aria-hidden="true">
        <path
          d="M4 5.5h16M4 12h16M4 18.5h10"
          fill="none"
          stroke="currentColor"
          stroke-width="1.8"
          stroke-linecap="round"
        />
      </svg>
      <span>{{ t('nav.analyses') }}</span>
    </RouterLink>
    <RouterLink to="/settings" class="tab" :class="{ on: section === 'settings' }">
      <svg viewBox="0 0 24 24" width="23" height="23" aria-hidden="true">
        <path
          d="M12 15.2a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4Z"
          fill="none"
          stroke="currentColor"
          stroke-width="1.7"
        />
        <path
          d="M19.2 13.3a7.9 7.9 0 0 0 0-2.6l1.6-1.2-1.7-3-1.9.8a7.4 7.4 0 0 0-2.3-1.3L14.5 4h-3.4l-.4 2a7.4 7.4 0 0 0-2.3 1.3l-1.9-.8-1.7 3 1.6 1.2a7.9 7.9 0 0 0 0 2.6l-1.6 1.2 1.7 3 1.9-.8a7.4 7.4 0 0 0 2.3 1.3l.4 2h3.4l.4-2a7.4 7.4 0 0 0 2.3-1.3l1.9.8 1.7-3-1.6-1.2Z"
          fill="none"
          stroke="currentColor"
          stroke-width="1.5"
          stroke-linejoin="round"
        />
      </svg>
      <span>{{ t('nav.settings') }}</span>
    </RouterLink>
  </nav>
</template>

<style scoped>
.app-bar {
  position: sticky;
  top: 0;
  z-index: 50;
  padding-top: var(--safe-top);
  background: rgba(0, 0, 0, 0.72);
  -webkit-backdrop-filter: saturate(180%) blur(22px);
  backdrop-filter: saturate(180%) blur(22px);
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}
.app-bar-inner {
  max-width: 1180px;
  height: 54px;
  margin: 0 auto;
  padding: 0 calc(18px + var(--safe-right)) 0 calc(18px + var(--safe-left));
  display: flex;
  align-items: center;
  gap: 22px;
}
.brand {
  display: flex;
  align-items: center;
  gap: 8px;
  /* the whole height of the bar can be tapped, not only the letters */
  align-self: stretch;
  color: var(--text);
  flex: none;
}
.name {
  font-weight: 700;
  font-size: 18px;
  letter-spacing: 0.09em;
}
.name b {
  color: var(--accent);
}
.beta {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #fff;
  background: var(--accent-button);
  border-radius: 99px;
  padding: 2px 7px;
}
.desktop-nav {
  display: flex;
  align-items: center;
  gap: 4px;
}
.desktop-nav a {
  color: var(--muted);
  font-size: 14px;
  font-weight: 600;
  padding: 7px 13px;
  border-radius: 99px;
}
.desktop-nav a:hover {
  color: var(--text);
  background: rgba(255, 255, 255, 0.06);
}
.desktop-nav a.on {
  color: var(--text);
  background: rgba(255, 255, 255, 0.12);
}
.bar-right {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-left: auto;
  min-width: 0;
}
.server-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.07);
  color: var(--muted);
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
}
.server-pill.gpu .dot {
  background: var(--accent);
  box-shadow: 0 0 8px rgba(10, 132, 255, 0.8);
}
.server-pill.offline .dot {
  background: var(--danger);
}
.dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--orange);
}
.server-text.short {
  display: none;
}
.lang-switch button {
  padding: 6px 10px;
  font-size: 12px;
}
.view.has-tabbar {
  padding-bottom: calc(62px + var(--safe-bottom));
}
.tabbar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 50;
  display: none;
  padding: 6px var(--safe-right) var(--safe-bottom) var(--safe-left);
  background: rgba(18, 18, 20, 0.82);
  -webkit-backdrop-filter: saturate(180%) blur(22px);
  backdrop-filter: saturate(180%) blur(22px);
  border-top: 1px solid rgba(255, 255, 255, 0.09);
}
.tab {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 3px;
  min-height: 48px;
  color: rgba(235, 235, 245, 0.55);
  font-size: 11px;
  font-weight: 600;
  -webkit-tap-highlight-color: transparent;
}
.tab.on {
  color: var(--accent);
}
.tab:active {
  opacity: 0.65;
}
@media (max-width: 760px) {
  .desktop-nav {
    display: none;
  }
  .tabbar {
    display: flex;
  }
  .app-bar-inner {
    height: 50px;
    padding: 0 calc(16px + var(--safe-right)) 0 calc(16px + var(--safe-left));
    gap: 10px;
  }
  /* the language switch stays on a phone (it is the one setting people look for at once), more compact */
  .lang-switch button {
    padding: 6px 8px;
    min-width: 44px;
  }
  .server-text {
    display: none;
  }
  .server-pill {
    padding: 6px;
  }
  /* offline is the one state that must be read at a glance: a red dot alone says too little.
     The short word ("offline") fits beside the brand and the language switch; the long one does not. */
  .server-pill.offline {
    padding: 6px 10px;
  }
  .server-pill.offline .server-text.short {
    display: inline;
  }
}
/* not enough room for the brand, the badge, the server and three languages: the badge goes */
@media (max-width: 480px) {
  .beta {
    display: none;
  }
}
</style>
