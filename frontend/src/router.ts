import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

// NitoMatch is a badminton-only analysis app. The analysis list is the home page.
const pages: RouteRecordRaw[] = [
  { path: '/', redirect: '/badminton' },
  {
    path: '/badminton',
    name: 'home',
    component: () => import('./views/HomeView.vue'),
  },
  {
    path: '/badminton/jobs/:id/setup',
    name: 'setup',
    component: () => import('./views/SetupView.vue'),
  },
  {
    path: '/badminton/jobs/:id',
    name: 'job',
    component: () => import('./views/JobView.vue'),
  },
  {
    path: '/settings',
    name: 'settings',
    component: () => import('./views/SettingsView.vue'),
  },
  // links of the first versions
  { path: '/jobs/:id/setup', redirect: (to) => `/badminton/jobs/${to.params.id}/setup` },
  { path: '/jobs/:id', redirect: (to) => `/badminton/jobs/${to.params.id}` },
]

export const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  scrollBehavior(to, _from, saved) {
    if (saved) return saved
    if (to.hash) return { el: to.hash, top: 72, behavior: 'smooth' }
    return { top: 0 }
  },
  routes: [...pages, { path: '/:pathMatch(.*)*', redirect: '/' }],
})
