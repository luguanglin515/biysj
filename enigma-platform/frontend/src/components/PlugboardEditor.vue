<script setup>
import { computed, ref } from 'vue'
import { ALPHABET } from '../constants'

const props = defineProps({
  modelValue: { type: Object, default: () => ({}) },
  disabled: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue'])
const pending = ref('')
const svgEl = ref(null)
const dragging = ref('')
const dragPos = ref(null)
const hoverLetter = ref('')
const startPoint = ref(null)

const ROW = 24
const TOP = 22
const LX = 62
const RX = 198

const left = computed(() => ALPHABET.slice(0, 13))
const right = computed(() => ALPHABET.slice(13))

const pairs = computed(() => {
  const seen = new Set()
  const out = []
  for (const [a, b] of Object.entries(props.modelValue)) {
    if (seen.has(a) || seen.has(b)) continue
    seen.add(a)
    seen.add(b)
    out.push([a, b])
  }
  return out
})

function yOf(letter) {
  const i = ALPHABET.indexOf(letter)
  return TOP + (i % 13) * ROW
}
function xOf(letter) {
  return ALPHABET.indexOf(letter) < 13 ? LX : RX
}

function curve(a, b) {
  const x1 = xOf(a)
  const y1 = yOf(a)
  const x2 = xOf(b)
  const y2 = yOf(b)
  const mx = (x1 + x2) / 2
  return `M ${x1} ${y1} C ${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}`
}

function partner(letter) {
  return props.modelValue[letter] || ''
}

function connect(a, b) {
  if (a === b) return
  const cur = { ...props.modelValue }
  const oldA = cur[a]
  const oldB = cur[b]
  if (oldA) delete cur[oldA]
  if (oldB) delete cur[oldB]
  delete cur[a]
  delete cur[b]
  cur[a] = b
  cur[b] = a
  pending.value = ''
  emit('update:modelValue', cur)
}

function click(letter) {
  if (props.disabled) return
  const cur = { ...props.modelValue }

  // 点击已连接的字母 -> 断开
  if (cur[letter]) {
    const p = cur[letter]
    delete cur[letter]
    delete cur[p]
    pending.value = ''
    emit('update:modelValue', cur)
    return
  }

  if (!pending.value) {
    pending.value = letter
    return
  }

  if (pending.value === letter) {
    pending.value = ''
    return
  }

  connect(pending.value, letter)
}

// ---------------- 拖拽连线 ----------------
function toSvg(evt) {
  const svg = svgEl.value
  if (!svg || !svg.createSVGPoint) return { x: 0, y: 0 }
  const pt = svg.createSVGPoint()
  pt.x = evt.clientX
  pt.y = evt.clientY
  const matrix = svg.getScreenCTM()
  if (!matrix) return { x: 0, y: 0 }
  const p = pt.matrixTransform(matrix.inverse())
  return { x: p.x, y: p.y }
}

function startDrag(letter, evt) {
  if (props.disabled) return
  dragging.value = letter
  hoverLetter.value = letter
  startPoint.value = { x: evt.clientX, y: evt.clientY }
  dragPos.value = toSvg(evt)
  // 捕获指针：拖出 SVG 边界后仍能收到 pointerup，不会卡在「拖拽中」
  try {
    svgEl.value?.setPointerCapture?.(evt.pointerId)
  } catch (e) {
    /* 某些浏览器不支持，忽略即可 */
  }
}

function onMove(evt) {
  if (!dragging.value) return
  dragPos.value = toSvg(evt)
  const el = document.elementFromPoint(evt.clientX, evt.clientY)
  const target = el && el.closest ? el.closest('[data-letter]') : null
  hoverLetter.value = target?.dataset?.letter || ''
}

function endDrag(evt) {
  if (!dragging.value) return
  const start = dragging.value
  const target = hoverLetter.value
  const moved = startPoint.value
    ? Math.hypot(evt.clientX - startPoint.value.x, evt.clientY - startPoint.value.y) > 6
    : false

  dragging.value = ''
  dragPos.value = null
  hoverLetter.value = ''

  if (moved && target && target !== start) {
    connect(start, target)
  } else if (!moved) {
    // 原地按下再松开，退化成点击选择
    click(start)
  }
}

function cancelDrag() {
  dragging.value = ''
  dragPos.value = null
  hoverLetter.value = ''
}

function clearAll() {
  if (props.disabled) return
  pending.value = ''
  emit('update:modelValue', {})
}
</script>

<template>
  <div class="plug">
    <div class="plug-head">
      <span class="tag brass">插线板 · {{ pairs.length }}/13 对</span>
      <span class="tip">
        {{ pending ? `已选中 ${pending}，再点一个字母完成连接` : '拖动一个字母到另一个字母即可插线；点击已连字母可断开' }}
      </span>
    </div>

    <svg
      ref="svgEl"
      viewBox="0 0 260 340"
      class="plug-svg"
      @pointermove="onMove"
      @pointerup="endDrag"
      @pointercancel="cancelDrag"
    >
      <path
        v-for="([a, b], i) in pairs"
        :key="'p' + i"
        :d="curve(a, b)"
        class="link"
      />

      <path
        v-if="dragging && dragPos"
        :d="`M ${xOf(dragging)} ${yOf(dragging)} L ${dragPos.x} ${dragPos.y}`"
        class="link-preview"
      />

      <g v-for="ch in ALPHABET" :key="ch">
        <circle
          :cx="xOf(ch)"
          :cy="yOf(ch)"
          r="9"
          class="jack"
          :class="{
            linked: !!partner(ch),
            pending: pending === ch,
            hovering: dragging && hoverLetter === ch,
          }"
        />
        <text
          :x="xOf(ch) + (ALPHABET.indexOf(ch) < 13 ? -16 : 16)"
          :y="yOf(ch) + 4"
          class="ch"
          :class="{ linked: !!partner(ch), pending: pending === ch }"
          :text-anchor="ALPHABET.indexOf(ch) < 13 ? 'end' : 'start'"
        >
          {{ ch }}
        </text>
        <circle
          :cx="xOf(ch)"
          :cy="yOf(ch)"
          r="14"
          class="hit"
          :data-letter="ch"
          @pointerdown.prevent="startDrag(ch, $event)"
        />
      </g>
    </svg>

    <div class="plug-foot">
      <span class="pairs mono">
        <template v-if="pairs.length">
          {{ pairs.map((p) => p.join('')).join('  ') }}
        </template>
        <template v-else>未插线</template>
      </span>
      <button class="sm ghost" :disabled="disabled || !pairs.length" @click="clearAll">清空</button>
    </div>
  </div>
</template>

<style scoped>
.plug {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.plug-head {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.tip {
  font-size: 11px;
  color: var(--text-faint);
}

.plug-svg {
  width: 100%;
  height: auto;
  display: block;
  touch-action: none;
  user-select: none;
}

.link {
  fill: none;
  stroke: var(--brass);
  stroke-width: 1.6;
  opacity: 0.75;
}

.link-preview {
  fill: none;
  stroke: var(--amber);
  stroke-width: 1.8;
  stroke-dasharray: 5 4;
  opacity: 0.9;
}

.jack.hovering {
  fill: rgba(255, 200, 97, 0.35);
  stroke: var(--amber);
  stroke-width: 2;
}

.jack {
  fill: #182027;
  stroke: #38454f;
  stroke-width: 1.2;
  transition: all 0.15s;
}

.jack.linked {
  fill: rgba(210, 162, 76, 0.18);
  stroke: var(--brass);
}

.jack.pending {
  fill: var(--brass);
  stroke: var(--glow);
}

.ch {
  font-family: var(--mono);
  font-size: 11px;
  fill: var(--text-dim);
  cursor: pointer;
}

.ch.linked {
  fill: var(--brass);
  font-weight: 700;
}

.ch.pending {
  fill: var(--amber);
  font-weight: 700;
}

.hit {
  fill: transparent;
  cursor: pointer;
}

.plug-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding-top: 4px;
  border-top: 1px solid var(--line-soft);
}

.pairs {
  font-size: 12px;
  color: var(--brass);
  letter-spacing: 1px;
}
</style>
