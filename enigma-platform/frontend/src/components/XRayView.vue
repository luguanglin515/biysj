<script setup>
import { computed } from 'vue'
import { ALPHABET } from '../constants'

const props = defineProps({
  rotorName: { type: String, default: 'I' },
  wiring: { type: String, default: '' },
  position: { type: String, default: 'A' },
  ring: { type: String, default: 'A' },
  highlightInput: { type: String, default: '' },
  highlightOutput: { type: String, default: '' },
})

const ROW_H = 21
const TOP = 28
const LEFT_X = 78
const RIGHT_X = 302

const shift = computed(() => {
  const p = props.position.charCodeAt(0) - 65
  const r = props.ring.charCodeAt(0) - 65
  return ((p - r) % 26 + 26) % 26
})

// 当前实际生效的映射：把转子本体接线按位置/环偏移旋转
const mapping = computed(() => {
  const w = props.wiring.split('').map((c) => c.charCodeAt(0) - 65)
  const s = shift.value
  return ALPHABET.map((_, i) => (w[(i + s) % 26] - s + 26) % 26)
})

const height = computed(() => TOP * 2 + 25 * ROW_H + 10)

function y(i) {
  return TOP + i * ROW_H
}

function curve(i, o) {
  const midX = (LEFT_X + RIGHT_X) / 2
  const y1 = y(i)
  const y2 = y(o)
  return `M ${LEFT_X} ${y1} C ${midX} ${y1}, ${midX} ${y2}, ${RIGHT_X} ${y2}`
}

const activeIdx = computed(() => {
  if (!props.highlightInput) return -1
  return props.highlightInput.charCodeAt(0) - 65
})

const activeOut = computed(() => {
  if (activeIdx.value < 0) return -1
  return mapping.value[activeIdx.value]
})

function isActive(i) {
  return i === activeIdx.value
}
</script>

<template>
  <div class="xray">
    <div class="xray-head">
      <span class="tag brass">转子 {{ rotorName }}</span>
      <span class="meta">
        窗口 {{ position }} · 环 {{ ring }} · 有效偏移 {{ shift }} · 26 根线只亮当前一根
      </span>
    </div>

    <svg :viewBox="`0 0 380 ${height}`" class="xray-svg">
      <!-- 未激活的线 -->
      <g opacity="0.42">
        <path
          v-for="(o, i) in mapping"
          :key="'bg' + i"
          :d="curve(i, o)"
          class="wire-bg"
        />
      </g>

      <!-- 激活的线 -->
      <path
        v-if="activeIdx >= 0"
        :d="curve(activeIdx, activeOut)"
        class="wire-active"
      />

      <!-- 左右字母 -->
      <g>
        <text
          v-for="(ch, i) in ALPHABET"
          :key="'l' + ch"
          :x="LEFT_X - 16"
          :y="y(i) + 4"
          class="lbl"
          :class="{ on: isActive(i) }"
        >
          {{ ch }}
        </text>
        <circle
          v-for="(ch, i) in ALPHABET"
          :key="'ld' + ch"
          :cx="LEFT_X"
          :cy="y(i)"
          r="2.6"
          class="dot"
          :class="{ on: isActive(i) }"
        />

        <text
          v-for="(ch, i) in ALPHABET"
          :key="'r' + ch"
          :x="RIGHT_X + 16"
          :y="y(i) + 4"
          class="lbl"
          :class="{ on: activeOut === i }"
        >
          {{ ch }}
        </text>
        <circle
          v-for="(ch, i) in ALPHABET"
          :key="'rd' + ch"
          :cx="RIGHT_X"
          :cy="y(i)"
          r="2.6"
          class="dot"
          :class="{ on: activeOut === i }"
        />
      </g>
    </svg>

    <div v-if="activeIdx >= 0" class="xray-foot mono">
      输入 <b>{{ highlightInput }}</b> → 内部第 {{ (activeIdx + shift) % 26 }} 号触点 → 输出
      <b>{{ ALPHABET[activeOut] }}</b>
    </div>
    <div v-else class="xray-foot faint">按下一个键，这里会高亮真正经过的那根线</div>
  </div>
</template>

<style scoped>
.xray {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.xray-head {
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

.xray-svg {
  width: 100%;
  max-width: 520px;
  max-height: 720px;
  display: block;
  margin: 0 auto;
}

.wire-bg {
  fill: none;
  stroke: #566774;
  stroke-width: 0.85;
}

.wire-active {
  fill: none;
  stroke: var(--amber);
  stroke-width: 2.2;
  filter: drop-shadow(0 0 5px rgba(255, 200, 97, 0.85));
}

.lbl {
  font-family: var(--mono);
  font-size: 9px;
  fill: var(--text-faint);
  text-anchor: end;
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

.xray-foot {
  font-size: 12px;
  color: var(--text-dim);
  padding: 7px 11px;
  background: #131a20;
  border-radius: 7px;
  border: 1px solid var(--line-soft);
}

.xray-foot b {
  color: var(--amber);
  font-size: 13px;
}

.xray-foot.faint {
  color: var(--text-faint);
}
</style>
