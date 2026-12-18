<script setup lang="ts">
// The tabs of a match page, the same for every sport. A tab with `to` is a link (its address can be shared),
// one without is a button and the page hears `pick`.
import type { RouteLocationRaw } from 'vue-router'

defineProps<{
  tabs: { id: string; label: string; to?: RouteLocationRaw; count?: number | null }[]
  active: string
  label?: string
}>()
defineEmits<{ pick: [id: string] }>()
</script>

<template>
  <nav class="match-tabs" role="tablist" :aria-label="label">
    <template v-for="x in tabs" :key="x.id">
      <RouterLink v-if="x.to" :to="x.to" role="tab" :aria-selected="x.id === active" :class="{ on: x.id === active }">
        {{ x.label }}<span v-if="x.count" class="count">{{ x.count }}</span>
      </RouterLink>
      <button
        v-else
        type="button"
        role="tab"
        :aria-selected="x.id === active"
        :class="{ on: x.id === active }"
        @click="$emit('pick', x.id)"
      >
        {{ x.label }}<span v-if="x.count" class="count">{{ x.count }}</span>
      </button>
    </template>
  </nav>
</template>

<style scoped>
.match-tabs {
  display: flex;
  gap: 2px;
  padding: 2px;
  overflow-x: auto;
  scrollbar-width: none;
  border-radius: 12px;
  background: rgba(118, 118, 128, 0.24);
  -webkit-overflow-scrolling: touch;
}
.match-tabs::-webkit-scrollbar {
  display: none;
}
.match-tabs a,
.match-tabs button {
  flex: none;
  background: none;
  border: 0;
  border-radius: 10px;
  color: var(--muted);
  font: inherit;
  font-weight: 600;
  font-size: 13px;
  padding: 9px 14px;
  cursor: pointer;
  white-space: nowrap;
  -webkit-tap-highlight-color: transparent;
}
.match-tabs a:hover,
.match-tabs button:hover {
  color: var(--text);
}
.match-tabs .on {
  background: #636366;
  color: #fff;
}
.count {
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: 99px;
  font-size: 11px;
  background: rgba(0, 0, 0, 0.22);
  color: inherit;
}
@media (hover: none), (pointer: coarse) {
  .match-tabs a,
  .match-tabs button {
    min-height: 44px;
  }
}
/* On a phone the tabs do not fit in one line (six of them are wider than the screen): they
   share the width over two lines instead of hiding the last ones in a scroll with no sign. */
@media (max-width: 640px) {
  .match-tabs {
    flex-wrap: wrap;
    overflow: visible;
  }
  .match-tabs a,
  .match-tabs button {
    flex: 1 1 28%;
    text-align: center;
    padding: 9px 6px;
  }
}
</style>
