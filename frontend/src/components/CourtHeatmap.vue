<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import type { PlayerStats } from '../lib/api'
import { COURT_LENGTH, COURT_WIDTH, NET_Y, courtLines } from '../lib/court'

const props = defineProps<{ heatmap: PlayerStats['heatmap']; color: string; label: string }>()
const canvas = ref<HTMLCanvasElement>()

// Drawn like the HUD map: court horizontal, side A on the left, x growing downwards.
const L0 = -1.2
const L1 = COURT_LENGTH + 1.2
const W0 = -0.8
const W1 = COURT_WIDTH + 0.8

function draw() {
  const c = canvas.value
  if (!c) return
  const dpr = window.devicePixelRatio || 1
  const cssW = c.clientWidth || 320
  const cssH = (cssW * (W1 - W0)) / (L1 - L0)
  c.width = Math.round(cssW * dpr)
  c.height = Math.round(cssH * dpr)
  c.style.height = `${cssH}px`
  const g = c.getContext('2d')!
  g.setTransform(dpr, 0, 0, dpr, 0, 0)
  const s = cssW / (L1 - L0)
  const X = (len: number) => (len - L0) * s
  const Y = (wid: number) => (wid - W0) * s

  g.fillStyle = '#0b1520'
  g.fillRect(0, 0, cssW, cssH)
  g.fillStyle = '#163024'
  g.fillRect(X(0), Y(0), COURT_LENGTH * s, COURT_WIDTH * s)

  const { x0, y0, cell, values } = props.heatmap
  let max = 0
  for (const row of values) for (const v of row) max = Math.max(max, v)
  if (max > 0) {
    for (let i = 0; i < values.length; i++) {
      for (let j = 0; j < values[i].length; j++) {
        const v = values[i][j] / max
        if (v < 0.02) continue
        const wx = x0 + i * cell // across the court
        const ly = y0 + j * cell // along the court
        g.globalAlpha = Math.min(0.95, 0.15 + Math.sqrt(v) * 0.85)
        g.fillStyle = props.color
        g.fillRect(X(ly), Y(wx), cell * s + 0.5, cell * s + 0.5)
      }
    }
  }
  g.globalAlpha = 1
  g.strokeStyle = 'rgba(220,230,235,0.55)'
  g.lineWidth = 1
  for (const [a, b] of courtLines()) {
    g.beginPath()
    g.moveTo(X(a[1]), Y(a[0]))
    g.lineTo(X(b[1]), Y(b[0]))
    g.stroke()
  }
  g.strokeStyle = '#ffffff'
  g.setLineDash([4, 4])
  g.lineWidth = 2
  g.beginPath()
  g.moveTo(X(NET_Y), Y(-0.3))
  g.lineTo(X(NET_Y), Y(COURT_WIDTH + 0.3))
  g.stroke()
  g.setLineDash([])
}

onMounted(() => {
  draw()
  new ResizeObserver(draw).observe(canvas.value!)
})
watch(() => [props.heatmap, props.color], draw)
</script>

<template>
  <canvas ref="canvas" class="heat" role="img" :aria-label="label" />
</template>

<style scoped>
.heat {
  width: 100%;
  display: block;
  border-radius: 4px;
  border: 1px solid var(--line);
}
</style>
