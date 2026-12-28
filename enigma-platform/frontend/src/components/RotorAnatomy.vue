<script setup>
import { computed } from 'vue'

const props = defineProps({
  anatomy: { type: Object, required: true },
  activeShell: { type: Number, default: -1 },
})
const emit = defineEmits(['pick', 'rotate-position', 'rotate-ring'])

const CX = 180
const CY = 180
const STEP = 360 / 26
const R_LETTER = 154
const R_NOTCH = 130
const R_CORE = 100
const R_WIRE = 64

const ALPHA = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'

const position = computed(() => props.anatomy.position.charCodeAt(0) - 65)
const ring = computed(() => props.anatomy.ring.charCodeAt(0) - 65)
const shift = computed(() => props.anatomy.shift)

const wiring = computed(() => props.anatomy.core_wiring.map((r) => r.out_idx))
const notchLetters = computed(() => props.anatomy.notch_letters || [])

function polar(r, deg) {
  const rad = ((deg - 90) * Math.PI) / 180
  return { x: CX + r * Math.cos(rad), y: CY + r * Math.sin(rad) }
}

function shellAngle(c) {
  return ((c % 26) + 26) % 26 * STEP
}

// 环上字母 L 落在哪个外壳触点
function ringLetterShell(letter) {
  const l = letter.charCodeAt(0) - 65
  return ((l - position.value) % 26 + 26) % 26
}

// 芯触点 k 落在哪个外壳触点
function coreShell(k) {
  return ((k - shift.value) % 26 + 26) % 26
}

const letterRing = computed(() =>
  ALPHA.split('').map((ch) => ({
    ch,
    shell: ringLetterShell(ch),
    angle: shellAngle(ringLetterShell(ch)),
  })),
)

const coreDots = computed(() =>
  Array.from({ length: 26 }, (_, k) => ({
    k,
    shell: coreShell(k),
    angle: shellAngle(coreShell(k)),
  })),
)

const notchMarks = computed(() =>
  notchLetters.value.map((ch) => {
    const shell = ringLetterShell(ch)
    return { ch, shell, angle: shellAngle(shell) }
  }),
)

// 选中外壳触点对应的整条通路
const active = computed(() => {
  const c = props.activeShell
  if (c == null || c < 0) return null
  const row = props.anatomy.contact_rows[c]
  return {
    shell: c,
    shellAngle: shellAngle(c),
    ringLetter: row.ring_letter,
    coreIn: row.core_in,
    coreOut: row.core_out,
    shellOut: row.shell_out,
    shellOutAngle: shellAngle(row.shell_out),
    coreInAngle: shellAngle(coreShell(row.core_in)),
    coreOutAngle: shellAngle(coreShell(row.core_out)),
  }
})

function wirePath(a, b, r = R_WIRE) {
  const p1 = polar(R_CORE - 4, a)
  const p2 = polar(R_CORE - 4, b)
  const mid = ((a + b) / 2) % 360
  const ctrl = polar(r, mid)
  return `M ${p1.x} ${p1.y} Q ${ctrl.x} ${ctrl.y} ${p2.x} ${p2.y}`
}

const wires = computed(() =>
  coreDots.value.map((d) => ({
    k: d.k,
    d: wirePath(d.angle, shellAngle(coreShell(wiring.value[d.k]))),
  })),
)

const activeWire = computed(() => {
  if (!active.value) return ''
  return wirePath(active.value.coreInAngle, active.value.coreOutAngle, R_WIRE - 6)
})

// 字母一律正立：只做平移，不随角度旋转，下半圈也保持可读
function labelTransform(angle, r) {
  const p = polar(r, angle)
  return `translate(${p.x} ${p.y})`
}

function onWheel(e) {
  // 普通滚轮 = 拨动窗口位置；按住 Shift = 转动字母环
  const dir = e.deltaY > 0 ? 1 : -1
  emit(e.shiftKey ? 'rotate-ring' : 'rotate-position', dir)
}
</script>

<template>
  <div class="anatomy">
    <div class="an-head">
      <span class="tag brass">转子 {{ anatomy.name }} 解剖</span>
      <span class="meta mono">
        窗口 {{ anatomy.position }} · 环 {{ anatomy.ring }} · 偏移 {{ anatomy.shift }}
      </span>
    </div>

    <svg viewBox="0 0 360 360" class="an-svg" @wheel.prevent="onWheel">
      <!-- 圆环底盘 -->
      <circle :cx="CX" :cy="CY" :r="R_LETTER + 16" class="disc" />
      <circle :cx="CX" :cy="CY" :r="R_CORE - 14" class="disc-inner" />

      <!-- 接线芯的 26 根固定连线 -->
      <g class="wires">
        <path v-for="w in wires" :key="'w' + w.k" :d="w.d" class="wire" />
      </g>

      <!-- 缺口环：缺口点 + 一条刻度指向字母环上对应的字母 -->
      <g v-for="n in notchMarks" :key="'n' + n.ch">
        <line
          :x1="polar(R_NOTCH + 5, n.angle).x"
          :y1="polar(R_NOTCH + 5, n.angle).y"
          :x2="polar(R_LETTER - 9, n.angle).x"
          :y2="polar(R_LETTER - 9, n.angle).y"
          class="notch-tick"
        />
        <circle :cx="polar(R_NOTCH, n.angle).x" :cy="polar(R_NOTCH, n.angle).y" r="4.5" class="notch-mark" />
      </g>

      <!-- 字母环 -->
      <g>
        <g
          v-for="l in letterRing"
          :key="'l' + l.ch"
          :transform="labelTransform(l.angle, R_LETTER)"
          class="letter-cell"
          :class="{
            win: l.shell === 0,
            notch: notchLetters.includes(l.ch),
            active: active && active.shell === l.shell,
          }"
          @click="emit('pick', l.shell)"
        >
          <text class="letter">{{ l.ch }}</text>
        </g>
      </g>

      <!-- 接线芯触点 -->
      <g>
        <circle
          v-for="d in coreDots"
          :key="'c' + d.k"
          :cx="polar(R_CORE, d.angle).x"
          :cy="polar(R_CORE, d.angle).y"
          r="2.8"
          class="core-dot"
          :class="{ active: active && (active.coreIn === d.k || active.coreOut === d.k) }"
        />
      </g>

      <!-- 选中通路 -->
      <path v-if="active" :d="activeWire" class="wire-active" />

      <!-- 内圈：窗口下方到底是哪两个芯触点 -->
      <g v-if="active">
        <circle :cx="polar(R_CORE, active.coreInAngle).x" :cy="polar(R_CORE, active.coreInAngle).y" r="6" class="pin in" />
        <circle :cx="polar(R_CORE, active.coreOutAngle).x" :cy="polar(R_CORE, active.coreOutAngle).y" r="6" class="pin out" />
      </g>

      <!-- 顶部窗口 -->
      <g class="window-mark">
        <path :d="`M ${CX - 9} 6 L ${CX + 9} 6 L ${CX} 26 Z`" />
      </g>

      <!-- 中心标签 -->
      <g class="hub">
        <text :x="CX" :y="CY - 12" class="hub-title">{{ anatomy.name }}</text>
        <text :x="CX" :y="CY + 8" class="hub-sub">偏移 {{ anatomy.shift }}</text>
        <text :x="CX" :y="CY + 24" class="hub-faint">滚轮转动 · Shift 调环</text>
      </g>
    </svg>

    <div class="legend">
      <span><i class="dot-core"></i>接线芯触点</span>
      <span><i class="dot-ring"></i>字母环字母</span>
      <span><i class="dot-notch"></i>缺口</span>
    </div>

    <div class="readout mono">
      <template v-if="active">
        外壳触点 <b>{{ ALPHA[active.shell] }}</b>
        → 环字母 <b>{{ active.ringLetter }}</b>
        → 芯触点 <b>{{ ALPHA[active.coreIn] }}</b>
        → 接线到 <b>{{ ALPHA[active.coreOut] }}</b>
        → 输出 <b>{{ ALPHA[active.shellOut] }}</b>
      </template>
      <template v-else>点一个环上字母，看它此刻落在接线芯的哪个触点上</template>
    </div>
  </div>
</template>

<style scoped>
.anatomy {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.an-head {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.meta {
  font-size: 11.5px;
  color: var(--text-faint);
}

.an-svg {
  width: 100%;
  max-width: 530px;
  margin: 0 auto;
  display: block;
  user-select: none;
}

.disc {
  fill: #141a20;
  stroke: var(--line);
  stroke-width: 1;
}

.disc-inner {
  fill: #10161b;
  stroke: var(--line-soft);
  stroke-width: 1;
}

.wire {
  fill: none;
  stroke: #3b4a56;
  stroke-width: 0.55;
  opacity: 0.32;
}

.wire-active {
  fill: none;
  stroke: var(--amber);
  stroke-width: 1.8;
  stroke-dasharray: 4 3;
  filter: drop-shadow(0 0 4px rgba(255, 200, 97, 0.8));
}

.letter-cell {
  cursor: pointer;
}

.letter {
  font-family: var(--mono);
  font-size: 9.5px;
  fill: #7d8e9c;
  text-anchor: middle;
  dominant-baseline: middle;
  transition: fill 0.15s;
}

.letter-cell.win .letter {
  fill: var(--amber);
  font-weight: 700;
}

.letter-cell.notch .letter {
  fill: var(--bad);
}

.letter-cell.active .letter {
  fill: #fff;
  font-weight: 700;
}

.letter-cell:hover .letter {
  fill: var(--brass);
}

.notch-mark {
  fill: var(--bad);
  opacity: 0.85;
}

.notch-tick {
  stroke: var(--bad);
  stroke-width: 1;
  stroke-dasharray: 2 3;
  opacity: 0.55;
}

.core-dot {
  fill: #55656f;
}

.core-dot.active {
  fill: var(--amber);
}

.pin.in {
  fill: none;
  stroke: var(--amber);
  stroke-width: 1.6;
}

.pin.out {
  fill: none;
  stroke: var(--blue);
  stroke-width: 1.6;
}

.window-mark path {
  fill: var(--brass);
}

.hub text {
  text-anchor: middle;
  font-family: var(--mono);
}

.hub-title {
  font-size: 15px;
  fill: var(--text);
  font-weight: 700;
}

.hub-sub {
  font-size: 10px;
  fill: var(--text-faint);
}

.hub-faint {
  font-size: 7.5px;
  fill: #46545f;
}

.legend {
  display: flex;
  gap: 14px;
  justify-content: center;
  font-size: 11px;
  color: var(--text-faint);
  flex-wrap: wrap;
}

.legend i {
  display: inline-block;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  margin-right: 4px;
}

.dot-core {
  background: #55656f;
}

.dot-ring {
  background: #7d8e9c;
}

.dot-notch {
  background: var(--bad);
}

.readout {
  font-size: 12px;
  color: var(--text-dim);
  padding: 8px 11px;
  background: #131a20;
  border-radius: 7px;
  border: 1px solid var(--line-soft);
  min-height: 36px;
  line-height: 1.6;
}

.readout b {
  color: var(--amber);
}
</style>
