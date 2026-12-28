<script setup>
import { computed } from 'vue'

const props = defineProps({
  reflector: { type: Object, required: true },
  highlight: { type: String, default: '' },
})

const ALPHA = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
const ROW = 13
const TOP = 18
const LEFT = 34
const RIGHT = 206
const W = 240

function y(i) {
  return TOP + i * ROW
}

const pairs = computed(() => props.reflector.pairs || [])

const activePair = computed(() => {
  if (!props.highlight) return null
  const ch = props.highlight.toUpperCase()
  return pairs.value.find((p) => p.a === ch || p.b === ch) || null
})

function arc(p) {
  const y1 = y(p.a_idx)
  const y2 = y(p.b_idx)
  const bulge = Math.min(90, 24 + Math.abs(p.a_idx - p.b_idx) * 3)
  const midX = (LEFT + RIGHT) / 2
  return `M ${LEFT} ${y1} C ${midX - bulge} ${y1}, ${midX + bulge} ${y2}, ${RIGHT} ${y2}`
}

const height = TOP * 2 + 25 * ROW
</script>

<template>
  <div class="refl">
    <div class="refl-head">
      <span class="tag brass">反射器 {{ reflector.name }}</span>
      <span class="meta">13 组固定配对 · 无固定点</span>
    </div>

    <svg :viewBox="`0 0 ${W} ${height}`" class="refl-svg">
      <g class="bg">
        <path v-for="(p, i) in pairs" :key="'b' + i" :d="arc(p)" />
      </g>

      <path v-if="activePair" :d="arc(activePair)" class="on" />

      <g>
        <text
          v-for="(ch, i) in ALPHA"
          :key="'l' + ch"
          :x="LEFT - 10"
          :y="y(i) + 3.5"
          class="lbl end"
          :class="{ on: activePair && (activePair.a === ch || activePair.b === ch) }"
        >
          {{ ch }}
        </text>
        <circle
          v-for="(ch, i) in ALPHA"
          :key="'ld' + ch"
          :cx="LEFT"
          :cy="y(i)"
          r="2.2"
          class="dot"
          :class="{ on: activePair && (activePair.a === ch || activePair.b === ch) }"
        />

        <text
          v-for="(ch, i) in ALPHA"
          :key="'r' + ch"
          :x="RIGHT + 10"
          :y="y(i) + 3.5"
          class="lbl start"
          :class="{ on: activePair && (activePair.a === ch || activePair.b === ch) }"
        >
          {{ ch }}
        </text>
        <circle
          v-for="(ch, i) in ALPHA"
          :key="'rd' + ch"
          :cx="RIGHT"
          :cy="y(i)"
          r="2.2"
          class="dot"
          :class="{ on: activePair && (activePair.a === ch || activePair.b === ch) }"
        />
      </g>
    </svg>

    <div class="refl-foot mono">
      <template v-if="activePair">
        <b>{{ activePair.a }}</b> ⇄ <b>{{ activePair.b }}</b>
        <span class="faint">（信号在此折返，回程走同一对线）</span>
      </template>
      <template v-else>
        13 对配对覆盖全部 26 个字母，因此反射器永远不会把字母接回它自己
      </template>
    </div>
  </div>
</template>

<style scoped>
.refl {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.refl-head {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.meta {
  font-size: 11.5px;
  color: var(--text-faint);
  font-family: var(--mono);
}

.refl-svg {
  width: 100%;
  max-width: 320px;
  display: block;
  margin: 0 auto;
}

.bg path {
  fill: none;
  stroke: #46545f;
  stroke-width: 0.8;
  opacity: 0.55;
}

.on {
  fill: none;
  stroke: var(--amber);
  stroke-width: 1.9;
  filter: drop-shadow(0 0 4px rgba(255, 200, 97, 0.7));
}

.lbl {
  font-family: var(--mono);
  font-size: 8.5px;
  fill: var(--text-faint);
}

.lbl.end {
  text-anchor: end;
}

.lbl.start {
  text-anchor: start;
}

.lbl.on {
  fill: var(--amber);
  font-weight: 700;
}

.dot {
  fill: #3a4753;
}

.dot.on {
  fill: var(--amber);
}

.refl-foot {
  font-size: 11.5px;
  color: var(--text-dim);
  padding: 7px 10px;
  background: #131a20;
  border-radius: 7px;
  border: 1px solid var(--line-soft);
  text-align: center;
}

.refl-foot b {
  color: var(--amber);
}

.faint {
  color: var(--text-faint);
}
</style>
