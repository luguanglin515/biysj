<script setup>
import { computed } from 'vue'

const props = defineProps({
  layers: { type: Array, default: () => [] },
  activeId: { type: String, default: '' },
  traceSteps: { type: Array, default: () => [] },
  exploded: { type: Boolean, default: true },
})
const emit = defineEmits(['select'])

// 信号经过的层（去重）
const passed = computed(() => {
  const set = new Set()
  for (const s of props.traceSteps) set.add(s.layer)
  return set
})

function tint(layer) {
  return passed.value.has(layer.id) ? 'passed' : ''
}
</script>

<template>
  <div class="machine" :class="{ flat: !exploded }">
    <template v-for="(l, i) in layers" :key="l.id">
      <button
        class="layer"
        :class="[l.kind, tint(l), { on: activeId === l.id }]"
        :style="{ '--i': i }"
        @click="emit('select', l.id)"
      >
        <span class="idx mono">{{ String(i + 1).padStart(2, '0') }}</span>

        <span class="art">
          <svg v-if="l.kind === 'keyboard'" viewBox="0 0 44 30">
            <g v-for="r in 3" :key="'kr' + r">
              <rect
                v-for="c in 6 - (r === 3 ? 1 : 0)"
                :key="`k${r}${c}`"
                :x="3 + (c - 1) * 6.6 + (r === 2 ? 3 : 0)"
                :y="3 + (r - 1) * 8"
                width="4.8"
                height="5"
                rx="1"
              />
            </g>
          </svg>

          <svg v-else-if="l.kind === 'plugboard'" viewBox="0 0 44 30">
            <g v-for="i2 in 13" :key="'pj' + i2">
              <circle :cx="10" :cy="2.6 + (i2 - 1) * 2" r="1.1" />
              <circle :cx="34" :cy="2.6 + (i2 - 1) * 2" r="1.1" />
            </g>
            <path
              v-for="(p, pi) in (l.detail.pairs || []).slice(0, 4)"
              :key="'pc' + pi"
              :d="`M 10 ${2.6 + pi * 2} Q 22 ${8 + pi * 3} 34 ${2.6 + ((pi * 5) % 13) * 2}`"
              class="plug-wire"
            />
          </svg>

          <svg v-else-if="l.kind === 'rotor'" viewBox="0 0 44 44">
            <circle cx="22" cy="22" r="16" />
            <circle cx="22" cy="22" r="9" class="thin" />
            <path d="M 22 4 L 25 10 L 19 10 Z" class="notch" />
            <g class="spokes">
              <line v-for="s in 8" :key="'s' + s" x1="22" y1="22" x2="22" y2="7" :transform="`rotate(${s * 45} 22 22)`" />
            </g>
          </svg>

          <svg v-else-if="l.kind === 'reflector'" viewBox="0 0 44 30">
            <g v-for="i2 in 6" :key="'rf' + i2">
              <circle :cx="9" :cy="4 + (i2 - 1) * 4" r="1.1" />
              <circle :cx="35" :cy="4 + (i2 - 1) * 4" r="1.1" />
              <path
                :d="`M 9 ${4 + (i2 - 1) * 4} Q 22 ${16 + (i2 - 3) * 2} 35 ${4 + ((i2 + 2) % 6) * 4}`"
                class="refl-wire"
              />
            </g>
          </svg>

          <svg v-else viewBox="0 0 44 30">
            <circle v-for="i2 in 12" :key="'lp' + i2" :cx="6 + ((i2 - 1) % 6) * 6.4" :cy="9 + Math.floor((i2 - 1) / 6) * 9" r="1.6" :class="{ lit: i2 === 3 }" />
          </svg>
        </span>

        <span class="label">
          <span class="title">{{ l.title }}</span>
          <span class="sub">{{ l.subtitle }}</span>
        </span>

        <span v-if="l.at_notch || l.detail?.at_notch" class="notch-flag">缺口</span>
      </button>

      <span v-if="i < layers.length - 1" class="link">
        <span class="arrow">›</span>
      </span>
    </template>
  </div>
</template>

<style scoped>
.machine {
  display: flex;
  align-items: stretch;
  gap: 0;
  overflow-x: auto;
  padding: 22px 2px 30px;
}

.layer {
  position: relative;
  flex: 1 1 0;
  min-width: 118px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 12px 8px 10px;
  border-radius: 10px;
  border: 1px solid var(--line);
  background: linear-gradient(180deg, #1d262d, #161d23);
  cursor: pointer;
  text-align: center;
  transition: transform 0.28s ease, border-color 0.16s, box-shadow 0.16s;
  transform: translateY(calc((var(--i) - 3) * 5px));
}

.machine.flat .layer {
  transform: none;
}

.layer:hover {
  border-color: var(--brass-soft);
}

.layer.on {
  border-color: var(--brass);
  box-shadow: 0 0 0 1px rgba(210, 162, 76, 0.35), 0 6px 22px rgba(0, 0, 0, 0.4);
}

.layer.passed {
  background: linear-gradient(180deg, #2a2418, #1a1710);
  border-color: rgba(255, 200, 97, 0.55);
}

.idx {
  position: absolute;
  top: 5px;
  left: 7px;
  font-size: 9px;
  color: var(--text-faint);
}

.art {
  width: 44px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-faint);
}

.art svg {
  width: 100%;
  height: 100%;
  overflow: visible;
}

.art rect,
.art circle {
  fill: none;
  stroke: #5c6d7a;
  stroke-width: 1;
}

.art .thin {
  stroke: #3d4a55;
}

.art .notch {
  fill: var(--bad);
  stroke: none;
}

.art .spokes line {
  stroke: #39464f;
  stroke-width: 0.7;
}

.art .plug-wire,
.art .refl-wire {
  fill: none;
  stroke: var(--brass-soft);
  stroke-width: 0.9;
  opacity: 0.8;
}

.art .lit {
  fill: var(--amber);
  stroke: var(--amber);
}

.passed .art rect,
.passed .art circle {
  stroke: var(--amber);
}

.label {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.title {
  font-size: 12px;
  color: var(--text);
  font-weight: 600;
  white-space: nowrap;
}

.sub {
  font-size: 9.5px;
  color: var(--text-faint);
  line-height: 1.4;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.notch-flag {
  position: absolute;
  top: 5px;
  right: 6px;
  font-size: 8.5px;
  padding: 0 5px;
  border-radius: 8px;
  color: var(--bad);
  border: 1px solid rgba(248, 113, 113, 0.4);
  animation: pulse 1.2s infinite;
}

.link {
  flex: 0 0 18px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.arrow {
  color: #3d4a55;
  font-size: 20px;
  line-height: 1;
}
</style>
