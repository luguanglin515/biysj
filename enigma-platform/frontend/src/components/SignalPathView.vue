<script setup>
import { computed, ref, watch, onUnmounted } from 'vue'

const props = defineProps({
  path: { type: Array, default: () => [] },
  speed: { type: Number, default: 170 },
})

// progress 表示已经点亮到第几段
const progress = ref(0)
const playing = ref(false)
let timer = null

const SEGMENTS = [
  { id: 'key-plug', x1: 70, x2: 215, y: 'top', label: '键盘 → 插线板' },
  { id: 'plug-r3', x1: 215, x2: 370, y: 'top', label: '插线板 → 转子 III' },
  { id: 'r3-r2', x1: 370, x2: 520, y: 'top', label: '转子 III → 转子 II' },
  { id: 'r2-r1', x1: 520, x2: 670, y: 'top', label: '转子 II → 转子 I' },
  { id: 'r1-refl', x1: 670, x2: 830, y: 'top', label: '转子 I → 反射器' },
  { id: 'refl-r1', x1: 830, x2: 670, y: 'bottom', label: '反射器 → 转子 I' },
  { id: 'r1-r2', x1: 670, x2: 520, y: 'bottom', label: '转子 I → 转子 II' },
  { id: 'r2-r3', x1: 520, x2: 370, y: 'bottom', label: '转子 II → 转子 III' },
  { id: 'r3-plug', x1: 370, x2: 215, y: 'bottom', label: '转子 III → 插线板' },
  { id: 'plug-lamp', x1: 215, x2: 70, y: 'bottom', label: '插线板 → 灯板' },
]

const NODES = [
  { key: 'keyboard', cx: 70, cy: 110, title: '键盘', tone: 'neutral' },
  { key: 'plug-top', cx: 215, cy: 110, title: '插线板', tone: 'brass' },
  { key: 'r3-top', cx: 370, cy: 110, title: '转子 III', tone: 'brass' },
  { key: 'r2-top', cx: 520, cy: 110, title: '转子 II', tone: 'brass' },
  { key: 'r1-top', cx: 670, cy: 110, title: '转子 I', tone: 'brass' },
  { key: 'reflector', cx: 830, cy: 190, title: '反射器', tone: 'blue' },
  { key: 'r1-bottom', cx: 670, cy: 270, title: '转子 I', tone: 'brass' },
  { key: 'r2-bottom', cx: 520, cy: 270, title: '转子 II', tone: 'brass' },
  { key: 'r3-bottom', cx: 370, cy: 270, title: '转子 III', tone: 'brass' },
  { key: 'plug-bottom', cx: 215, cy: 270, title: '插线板', tone: 'brass' },
  { key: 'lampboard', cx: 70, cy: 270, title: '灯板', tone: 'neutral' },
]

// 每段与节点的对应关系（哪一段经过哪个节点）
const SEG_TO_NODE = {
  'key-plug': ['keyboard', 'plug-top'],
  'plug-r3': ['plug-top', 'r3-top'],
  'r3-r2': ['r3-top', 'r2-top'],
  'r2-r1': ['r2-top', 'r1-top'],
  'r1-refl': ['r1-top', 'reflector'],
  'refl-r1': ['reflector', 'r1-bottom'],
  'r1-r2': ['r1-bottom', 'r2-bottom'],
  'r2-r3': ['r2-bottom', 'r3-bottom'],
  'r3-plug': ['r3-bottom', 'plug-bottom'],
  'plug-lamp': ['plug-bottom', 'lampboard'],
}

const activeNodes = computed(() => {
  const set = new Set()
  for (let i = 0; i < progress.value && i < SEGMENTS.length; i++) {
    ;(SEG_TO_NODE[SEGMENTS[i].id] || []).forEach((n) => set.add(n))
  }
  return set
})

function segPath(seg) {
  const y = seg.y === 'top' ? 110 : 270
  if (seg.id === 'r1-refl') {
    return `M ${seg.x1} ${y} L ${seg.x2} ${y} L ${seg.x2} 270`
  }
  return `M ${seg.x1} ${y} L ${seg.x2} ${y}`
}

function segActive(i) {
  return i < progress.value
}

function labelFor(seg, i) {
  const step = props.path[i]
  if (!step) return ''
  return `${step.input} → ${step.output}`
}

// 节点上显示的字母
function nodeText(nodeKey) {
  const idx = SEGMENTS.findIndex((s) => {
    const nodes = SEG_TO_NODE[s.id] || []
    return nodes[1] === nodeKey
  })
  if (idx >= 0 && props.path[idx]) return props.path[idx].output
  const idx2 = SEGMENTS.findIndex((s) => (SEG_TO_NODE[s.id] || [])[0] === nodeKey)
  if (idx2 >= 0 && props.path[idx2]) return props.path[idx2].input
  return ''
}

function stop() {
  if (timer) {
    clearTimeout(timer)
    timer = null
  }
  playing.value = false
}

function play() {
  stop()
  progress.value = 0
  if (!props.path.length) return
  playing.value = true
  let i = 0
  const tick = () => {
    i += 1
    progress.value = i
    if (i >= SEGMENTS.length) {
      playing.value = false
      return
    }
    timer = setTimeout(tick, props.speed)
  }
  timer = setTimeout(tick, 120)
}

function finish() {
  stop()
  progress.value = SEGMENTS.length
}

watch(
  () => props.path,
  (p) => {
    if (p && p.length) play()
    else {
      stop()
      progress.value = 0
    }
  },
  { immediate: true, deep: true },
)

onUnmounted(stop)

defineExpose({ play, finish })
</script>

<template>
  <div class="signal-view">
    <div class="toolbar">
      <span class="hint">
        <template v-if="path.length">
          正在显示 {{ path.length }} 个信号步骤 · 第 {{ Math.min(progress, path.length) }} 步
        </template>
        <template v-else>按下一个键，观察信号如何在机器里穿行</template>
      </span>
      <div class="row" style="gap: 6px">
        <button class="sm ghost" :disabled="!path.length" @click="play">重放</button>
        <button class="sm ghost" :disabled="!path.length" @click="finish">显示全部</button>
      </div>
    </div>

    <svg viewBox="0 0 900 380" class="canvas">
      <defs>
        <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="3.2" result="b" />
          <feMerge>
            <feMergeNode in="b" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      <!-- 连线 -->
      <g>
        <path
          v-for="(seg, i) in SEGMENTS"
          :key="seg.id"
          :d="segPath(seg)"
          class="wire"
          :class="{ live: segActive(i) }"
        />
      </g>

      <!-- 节点 -->
      <g v-for="node in NODES" :key="node.key">
        <rect
          :x="node.cx - 46"
          :y="node.cy - 29"
          width="92"
          height="58"
          rx="9"
          class="node"
          :class="[node.tone, { on: activeNodes.has(node.key) }]"
        />
        <text :x="node.cx" :y="node.cy - 10" class="node-title">{{ node.title }}</text>
        <text :x="node.cx" :y="node.cy + 16" class="node-letter">
          {{ nodeText(node.key) || '·' }}
        </text>
      </g>

      <!-- 段上的字母标注 -->
      <g v-for="(seg, i) in SEGMENTS" :key="seg.id + '-label'">
        <text
          v-if="segActive(i) && labelFor(seg, i)"
          :x="(seg.x1 + seg.x2) / 2"
          :y="(seg.y === 'top' ? 110 : 270) - 14"
          class="seg-label"
        >
          {{ labelFor(seg, i) }}
        </text>
      </g>
    </svg>

    <!-- 明细 -->
    <div class="steps">
      <div
        v-for="(step, i) in path"
        :key="i"
        class="step"
        :class="{ on: i < progress }"
      >
        <span class="idx">{{ String(i + 1).padStart(2, '0') }}</span>
        <span class="mod">{{ step.label }}</span>
        <span class="io mono">{{ step.input }} <em>→</em> {{ step.output }}</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.signal-view {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.hint {
  font-size: 12px;
  color: var(--text-faint);
}

.canvas {
  width: 100%;
  height: auto;
  display: block;
}

.wire {
  fill: none;
  stroke: #2b3742;
  stroke-width: 2;
  stroke-linecap: round;
  transition: stroke 0.22s, stroke-width 0.22s;
}

.wire.live {
  stroke: var(--brass);
  stroke-width: 2.6;
  filter: url(#glow);
  stroke-dasharray: 6 5;
  animation: dash 0.75s linear infinite;
}

@keyframes dash {
  to {
    stroke-dashoffset: -22;
  }
}

.node {
  fill: #161d23;
  stroke: #2c3843;
  stroke-width: 1;
  transition: all 0.24s;
}

.node.brass {
  fill: #1b2229;
}

.node.blue {
  fill: #171f28;
}

.node.on {
  fill: #262019;
  stroke: var(--brass);
  filter: url(#glow);
}

.node.blue.on {
  fill: #14202c;
  stroke: var(--blue);
}

.node-title {
  font-family: var(--sans);
  font-size: 10.5px;
  fill: var(--text-faint);
  text-anchor: middle;
  letter-spacing: 0.4px;
}

.node-letter {
  font-family: var(--mono);
  font-size: 19px;
  font-weight: 700;
  fill: var(--text-dim);
  text-anchor: middle;
  transition: fill 0.24s;
}

.node.on + .node-title {
  fill: var(--brass);
}

.seg-label {
  font-family: var(--mono);
  font-size: 11px;
  fill: var(--amber);
  text-anchor: middle;
  opacity: 0.9;
}

.steps {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 6px;
}

.step {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 9px;
  border-radius: 6px;
  background: #131a20;
  border: 1px solid var(--line-soft);
  font-size: 12px;
  opacity: 0.4;
  transition: all 0.2s;
}

.step.on {
  opacity: 1;
  border-color: rgba(210, 162, 76, 0.35);
  background: rgba(210, 162, 76, 0.06);
}

.idx {
  font-family: var(--mono);
  font-size: 10px;
  color: var(--text-faint);
}

.mod {
  color: var(--text-dim);
  flex: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.io {
  color: var(--amber);
  font-size: 11.5px;
}

.io em {
  color: var(--text-faint);
  font-style: normal;
}
</style>
