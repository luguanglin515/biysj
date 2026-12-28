<script setup>
import { computed, onBeforeUnmount } from 'vue'

const props = defineProps({
  name: { type: String, required: true },
  slot: { type: String, default: 'left' },
  position: { type: String, default: 'A' },
  ring: { type: String, default: 'A' },
  atNotch: { type: Boolean, default: false },
  highlight: { type: Boolean, default: false },
})

const emit = defineEmits(['shift', 'cycle-ring'])

const prev = computed(() => {
  const c = props.position.charCodeAt(0) - 65
  return String.fromCharCode(65 + ((c + 25) % 26))
})
const next = computed(() => {
  const c = props.position.charCodeAt(0) - 65
  return String.fromCharCode(65 + ((c + 1) % 26))
})

const slotLabel = computed(
  () => ({ left: '左', middle: '中', right: '右' }[props.slot] || ''),
)

// 滚轮：直接拨窗口；按住 Shift 改环设置
function onWheel(e) {
  const dir = e.deltaY > 0 ? -1 : 1
  if (e.shiftKey) emit('cycle-ring', dir)
  else emit('shift', dir)
}

// 按住上下拖动，每 16px 拨一格，接近真实手指拨轮的手感
let dragFrom = null
const PX_PER_STEP = 16

function onDown(e) {
  if (e.button !== 0) return
  dragFrom = e.clientY
  window.addEventListener('mousemove', onMove)
  window.addEventListener('mouseup', onUp)
}

function onMove(e) {
  if (dragFrom == null) return
  const dy = dragFrom - e.clientY
  if (Math.abs(dy) >= PX_PER_STEP) {
    const steps = Math.trunc(dy / PX_PER_STEP)
    emit('shift', steps)
    dragFrom = e.clientY
  }
}

function onUp() {
  dragFrom = null
  window.removeEventListener('mousemove', onMove)
  window.removeEventListener('mouseup', onUp)
}

onBeforeUnmount(onUp)
</script>

<template>
  <div
    class="rotor"
    :class="{ lit: highlight, notch: atNotch }"
    title="滚轮拨动窗口 · 按住 Shift 滚轮改环 · 也可以按住上下拖动"
    @wheel.prevent="onWheel"
    @mousedown="onDown"
  >
    <div class="head">
      <span class="slot">{{ slotLabel }}</span>
      <span class="name">{{ name }}</span>
    </div>

    <button class="arrow" title="向上拨一格" @click.stop="emit('shift', 1)">▲</button>

    <div class="window">
      <span class="ghost">{{ prev }}</span>
      <span class="letter" :key="position">{{ position }}</span>
      <span class="ghost">{{ next }}</span>
    </div>

    <button class="arrow" title="向下拨一格" @click.stop="emit('shift', -1)">▼</button>

    <div class="foot">
      <span class="ring-label">环</span>
      <button
        class="ring"
        title="点击切换环设置（Shift+滚轮可反向）"
        @click.stop="emit('cycle-ring', 1)"
      >{{ ring }}</button>
    </div>

    <div v-if="atNotch" class="notch-flag">缺口</div>
  </div>
</template>

<style scoped>
.rotor {
  position: relative;
  width: 92px;
  padding: 10px 8px 8px;
  border-radius: 9px;
  background: linear-gradient(180deg, #263038, #1a222a);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  transition: all 0.2s;
  cursor: grab;
  user-select: none;
}

.rotor:active {
  cursor: grabbing;
}

.rotor.lit {
  border-color: var(--brass);
  box-shadow: 0 0 22px rgba(210, 162, 76, 0.3);
}

.rotor.notch {
  border-color: var(--warn);
}

.head {
  display: flex;
  align-items: baseline;
  gap: 5px;
}

.slot {
  font-size: 10px;
  color: var(--text-faint);
}

.name {
  font-family: var(--mono);
  font-size: 12px;
  color: var(--brass);
  letter-spacing: 0.5px;
}

.arrow {
  width: 100%;
  padding: 1px 0;
  font-size: 9px;
  line-height: 1.4;
  background: transparent;
  border: none;
  color: var(--text-faint);
  cursor: pointer;
}

.arrow:hover {
  color: var(--brass);
  background: transparent;
}

.window {
  width: 100%;
  height: 74px;
  border-radius: 7px;
  background: radial-gradient(circle at 50% 40%, #f4ebd6, #d9cbb0);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  box-shadow: inset 0 2px 8px rgba(0, 0, 0, 0.35);
}

.letter {
  font-family: var(--mono);
  font-size: 32px;
  font-weight: 700;
  color: #1c1508;
  line-height: 1;
  animation: roll-in 0.18s ease;
}

/* 字母换位时向下滚入，模拟转子翻动 */
@keyframes roll-in {
  from {
    transform: translateY(40%);
    opacity: 0;
  }
  to {
    transform: translateY(0);
    opacity: 1;
  }
}

.ghost {
  font-family: var(--mono);
  font-size: 10px;
  color: rgba(28, 21, 8, 0.32);
  line-height: 1.4;
}

.foot {
  display: flex;
  align-items: center;
  gap: 5px;
  margin-top: 2px;
}

.ring-label {
  font-size: 10px;
  color: var(--text-faint);
}

.ring {
  padding: 1px 8px;
  font-family: var(--mono);
  font-size: 11px;
  border-radius: 4px;
  background: #10161b;
  color: var(--blue);
  border: 1px solid var(--line);
}

.ring:hover {
  border-color: var(--blue);
  background: #10161b;
}

.notch-flag {
  position: absolute;
  top: -8px;
  right: -6px;
  font-size: 9px;
  padding: 1px 6px;
  border-radius: 10px;
  background: var(--warn);
  color: #1a1205;
  font-weight: 700;
}
</style>
